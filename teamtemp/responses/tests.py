"""Unit tests for TeamTemp submit, archive, reset, and chart helpers."""

from __future__ import absolute_import

import csv
from datetime import date, datetime, timedelta
from decimal import Decimal
import io
import os
from unittest import mock
import pytz

from django.contrib.auth.hashers import make_password
from django.test import TestCase
from django.utils import timezone

from teamtemp.responses.models import (
    TeamResponseHistory,
    Teams,
    TeamTemperature,
    TemperatureResponse,
    User,
)
from teamtemp.views import (
    auto_archive_surveys,
    generate_wordcloud,
    populate_chart_data_structures,
    scheduled_archive,
)


class SubmitDoublePostTests(TestCase):
    def setUp(self):
        self.creator = User.objects.create(id="CREATOR1")
        self.survey = TeamTemperature.objects.create(
            id="SURVEY01",
            creation_date=date.today(),
            creator=self.creator,
            password=make_password("secret"),
        )
        Teams.objects.create(request=self.survey, team_name="ALPHA")

    def test_post_redirects_and_repeated_post_without_id_updates_single_row(self):
        url = "/SURVEY01/ALPHA"
        resp1 = self.client.post(url, {"score": "7", "word": "good"})
        self.assertEqual(resp1.status_code, 302)
        self.assertEqual(resp1["Location"], url)

        # Simulates browser refresh resubmitting the initial POST with no id.
        resp2 = self.client.post(url, {"score": "9", "word": "great"})
        self.assertEqual(resp2.status_code, 302)

        rows = list(TemperatureResponse.objects.filter(request=self.survey, team_name="ALPHA", archived=False))
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0].score, 9)
        self.assertEqual(rows[0].word, "great")

        get_resp = self.client.get(url)
        self.assertEqual(get_resp.status_code, 200)

    def test_post_ignores_forged_id_belonging_to_another_user(self):
        other = User.objects.create(id="OTHERUSR")
        other_row = TemperatureResponse.objects.create(
            request=self.survey,
            responder=other,
            score=4,
            word="tired",
            team_name="ALPHA",
            archived=False,
            response_date=timezone.now(),
        )
        resp = self.client.post(
            "/SURVEY01/ALPHA",
            {"id": str(other_row.id), "score": "10", "word": "hijack"},
        )
        self.assertEqual(resp.status_code, 302)
        other_row.refresh_from_db()
        self.assertEqual(other_row.score, 4)
        self.assertEqual(other_row.word, "tired")
        self.assertEqual(TemperatureResponse.objects.filter(request=self.survey).count(), 2)

    def test_get_and_post_tolerate_preexisting_duplicate_rows(self):
        session = self.client.session
        session["userid"] = "DUPUSER1"
        session.save()
        user = User.objects.create(id="DUPUSER1")
        t1 = timezone.now() - timedelta(minutes=5)
        t2 = timezone.now()
        older = TemperatureResponse.objects.create(
            request=self.survey, responder=user, score=5, word="old", team_name="ALPHA", archived=False, response_date=t1
        )
        newer = TemperatureResponse.objects.create(
            request=self.survey, responder=user, score=8, word="new", team_name="ALPHA", archived=False, response_date=t2
        )

        get_resp = self.client.get("/SURVEY01/ALPHA")
        self.assertEqual(get_resp.status_code, 200)
        self.assertEqual(get_resp.context["response_id"], newer.id)

        post_resp = self.client.post("/SURVEY01/ALPHA", {"score": "6", "word": "updated"})
        self.assertEqual(post_resp.status_code, 302)
        newer.refresh_from_db()
        older.refresh_from_db()
        self.assertEqual(newer.score, 6)
        self.assertEqual(newer.word, "updated")
        self.assertEqual(older.score, 5)
        self.assertEqual(TemperatureResponse.objects.filter(request=self.survey, responder=user).count(), 2)


class ResetAndArchiveTests(TestCase):
    def setUp(self):
        self.creator = User.objects.create(id="ADMIN001")
        self.survey = TeamTemperature.objects.create(
            id="ARCH0001",
            creation_date=date.today(),
            creator=self.creator,
            password=make_password("secret"),
            archive_schedule=7,
            archive_date=None,
        )
        Teams.objects.create(request=self.survey, team_name="ALPHA")

    def test_manual_reset_records_history_average_and_archive_date(self):
        u1 = User.objects.create(id="U0000001")
        u2 = User.objects.create(id="U0000002")
        TemperatureResponse.objects.create(
            request=self.survey, responder=u1, score=6, word="ok", team_name="ALPHA", response_date=timezone.now()
        )
        TemperatureResponse.objects.create(
            request=self.survey, responder=u2, score=8, word="good", team_name=None, response_date=timezone.now()
        )
        session = self.client.session
        session["is_admin_ARCH0001"] = True
        session.save()

        resp = self.client.get("/reset/ARCH0001")
        self.assertEqual(resp.status_code, 302)

        self.survey.refresh_from_db()
        self.assertIsNotNone(self.survey.archive_date)
        history = {h.team_name: h for h in TeamResponseHistory.objects.filter(request=self.survey)}
        self.assertEqual(set(history.keys()), {"ALPHA", "", "Average"})
        self.assertEqual(history["ALPHA"].archive_date, self.survey.archive_date)
        self.assertEqual(history[""].average_score, Decimal("8"))
        self.assertEqual(history["Average"].average_score, Decimal("7"))
        self.assertEqual(history["Average"].responder_count, 2)
        self.assertEqual(
            TemperatureResponse.objects.filter(request=self.survey, archived=True, archive_date=self.survey.archive_date).count(),
            2,
        )

    def test_scheduled_archive_merges_null_and_empty_team_names(self):
        u1 = User.objects.create(id="U0000003")
        u2 = User.objects.create(id="U0000004")
        TemperatureResponse.objects.create(
            request=self.survey, responder=u1, score=6, word="calm", team_name=None, response_date=timezone.now()
        )
        TemperatureResponse.objects.create(
            request=self.survey, responder=u2, score=10, word="great", team_name="", response_date=timezone.now()
        )
        scheduled_archive(None, "ARCH0001")

        history = {h.team_name: h for h in TeamResponseHistory.objects.filter(request=self.survey)}
        self.assertEqual(set(history.keys()), {"", "Average"})
        self.assertEqual(history[""].average_score, Decimal("8"))
        self.assertEqual(history[""].responder_count, 2)

    def test_auto_archive_surveys_handles_none_archive_date(self):
        auto_archive_surveys(None)
        self.survey.refresh_from_db()
        self.assertIsNotNone(self.survey.archive_date)


class ChartDataTests(TestCase):
    def test_populate_chart_handles_null_duplicate_empty_and_average_only(self):
        creator = User.objects.create(id="CHART001")
        survey = TeamTemperature.objects.create(
            id="CHRT0001", creation_date=date.today(), creator=creator, password=make_password("secret")
        )
        ts = datetime(2026, 12, 1, 0, 0, tzinfo=pytz.UTC)
        h_null = TeamResponseHistory.objects.create(
            request=survey, average_score=Decimal("7.5"), word_list="ok ", responder_count=2, team_name=None, archive_date=ts
        )
        opts, table_json, team_index = populate_chart_data_structures(
            "Team Temperature",
            [{"team_name": None}, {"team_name": ""}, {"team_name": "Average"}],
            [h_null],
            "UTC",
        )
        self.assertEqual(team_index, 1)
        self.assertIn("Average", table_json)

        h_avg_only = TeamResponseHistory.objects.create(
            request=survey, average_score=Decimal("7.5"), word_list="", responder_count=2, team_name="Average", archive_date=ts
        )
        _, empty_json, _ = populate_chart_data_structures(
            "Team Temperature", [{"team_name": "Average"}], [h_avg_only], "UTC"
        )
        self.assertIn("Average", empty_json)


class UnicodeExportWordCloudAndWsgiTests(TestCase):
    def setUp(self):
        self.creator = User.objects.create(id="UNI00001")
        self.survey = TeamTemperature.objects.create(
            id="UNISURV1",
            creation_date=date.today(),
            creator=self.creator,
            password=make_password("secret"),
        )
        self.sample_words = "great 😊🚀 最高 你好 café مرحبا 팀"

    def test_csv_export_preserves_emoji_and_non_ascii_languages(self):
        TeamResponseHistory.objects.create(
            request=self.survey,
            average_score=Decimal("8.5"),
            word_list=self.sample_words,
            responder_count=6,
            team_name="ALPHA",
            archive_date=datetime(2026, 12, 1, 0, 0, tzinfo=pytz.UTC),
        )
        session = self.client.session
        session["is_admin_UNISURV1"] = True
        session.save()

        resp = self.client.get("/export/UNISURV1")
        self.assertEqual(resp.status_code, 200)
        self.assertIn("text/csv", resp["Content-Type"])

        decoded = resp.content.decode("utf-8")
        rows = list(csv.DictReader(io.StringIO(decoded)))
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["word_list"], self.sample_words)
        self.assertEqual(rows[0]["team_name"], "ALPHA")

    def test_generate_wordcloud_sends_emoji_and_non_ascii_json_payload(self):
        fake_response = mock.Mock()
        fake_response.status_code = 200
        fake_response.text = '{"url": "https://example.com/wc.png"}'
        fake_response.json.return_value = {"url": "https://example.com/wc.png"}

        with mock.patch.dict(os.environ, {"XMASHAPEKEY": "test-key"}), \
             mock.patch("teamtemp.views.requests.post", return_value=fake_response) as mock_post, \
             mock.patch("teamtemp.views.save_url", return_value="media/wordcloud_images/wc.png"):
            result = generate_wordcloud(self.sample_words)

        self.assertEqual(result, "media/wordcloud_images/wc.png")
        mock_post.assert_called_once()
        sent_json = mock_post.call_args.kwargs["json"]
        self.assertEqual(sent_json["textblock"], self.sample_words.lower())

    def test_wsgi_application_imports_cleanly_without_dj_static(self):
        import teamtemp.wsgi

        self.assertTrue(callable(teamtemp.wsgi.application))
