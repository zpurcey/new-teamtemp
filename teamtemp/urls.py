from __future__ import absolute_import
#from django.conf.urls import patterns, include
from django.conf.urls.static import static
from django.urls import re_path 
from django.views.generic import TemplateView
from django.conf import settings

from teamtemp.views import home, admin, submit, reset, bvc, team, cron, set, filter, export

#app_name = 'teamtemp'

urlpatterns = [
    re_path(r'^cs$', home, {'survey_type' : 'CUSTOMERFEEDBACK'}, name='home'),
    re_path(r'^drs$', home, {'survey_type' : 'DEPT-REGION-SITE'}, name='home'),
    re_path(r'^$', home, name='home'),
    re_path(r'^about$', TemplateView.as_view(template_name='about.html'), name='about'),
    re_path(r'^admin/(?P<survey_id>[0-9a-zA-Z]{8})$', admin, name='admin'),
    re_path(r'^set/(?P<survey_id>[0-9a-zA-Z]{8})$', set, name='set'),
    re_path(r'^admin/(?P<survey_id>[0-9a-zA-Z]{8})/(?P<team_name>[-\w]{1,64})$', admin, name='admin'),
    re_path(r'^(?P<survey_id>[0-9a-zA-Z]{8})/(?P<team_name>[-\w]{1,64})$', submit, name='submit'),

    re_path(r'^bvc/(?P<survey_id>[0-9a-zA-Z]{8})$', bvc, name='bvc'),
    re_path(r'^bvc/(?P<survey_id>[0-9a-zA-Z]{8})/i(?P<num_iterations>[0-9]{1,3})$', bvc, name='bvc'),
    re_path(r'^bvc/(?P<survey_id>[0-9a-zA-Z]{8})/(?P<team_name>[-\w]{1,64})/i(?P<num_iterations>[0-9]{1,3})$', bvc, name='bvc'),
    re_path(r'^bvc/(?P<survey_id>[0-9a-zA-Z]{8})/(?P<archive_id>[0-9]{1,20})$', bvc, name='bvc'),
    re_path(r'^bvc/(?P<survey_id>[0-9a-zA-Z]{8})/(?P<team_name>[-\w]{1,64})$', bvc, name='bvc'),
    re_path(r'^bvc/(?P<survey_id>[0-9a-zA-Z]{8})/(?P<team_name>[-\w]{1,64})/(?P<archive_id>[0-9]{1,20})$', bvc, name='bvc'),

    re_path(r'^bvc/(?P<survey_id>[0-9a-zA-Z]{8})/region=(?P<region_names>[-\w\,]{1,64})$', bvc, name='bvc'),
    re_path(r'^bvc/(?P<survey_id>[0-9a-zA-Z]{8})/site=(?P<site_names>[-\w\,]{1,64})$', bvc, name='bvc'),
    re_path(r'^bvc/(?P<survey_id>[0-9a-zA-Z]{8})/dept=(?P<dept_names>[-\w\,]{1,64})$', bvc, name='bvc'),

    re_path(r'^bvc/(?P<survey_id>[0-9a-zA-Z]{8})/(?P<archive_id>[0-9]{1,20})/dept=(?P<dept_names>[-\w\,]{0,64})/region=(?P<region_names>[-\w\,]{0,64})/site=(?P<site_names>[-\w\,]{0,64})$', bvc, name='bvc'),
    re_path(r'^bvc/(?P<survey_id>[0-9a-zA-Z]{8})/dept=(?P<dept_names>[-\w\,]{0,64})/region=(?P<region_names>[-\w\,]{0,64})/site=(?P<site_names>[-\w\,]{0,64})$', bvc, name='bvc'),

    re_path(r'^bvc/(?P<survey_id>[0-9a-zA-Z]{8})/(?P<archive_id>[0-9]{1,20})/region=(?P<region_name>[-\w\,]{1,64})$', bvc, name='bvc'),
    re_path(r'^bvc/(?P<survey_id>[0-9a-zA-Z]{8})/(?P<archive_id>[0-9]{1,20})/site=(?P<site_name>[-\w\,]{1,64})$', bvc, name='bvc'),
    re_path(r'^bvc/(?P<survey_id>[0-9a-zA-Z]{8})/(?P<archive_id>[0-9]{1,20})/dept=(?P<dept_name>[-\w\,]{1,64})$', bvc, name='bvc'),
                       
    re_path(r'^reset/(?P<survey_id>[0-9a-zA-Z]{8})$', reset, name='reset'),
    re_path(r'^cron/(?P<pin>[0-9]{4})$', cron, name='cron'),
    re_path(r'^export/(?P<survey_id>[0-9a-zA-Z]{8})$', export, name='export'),
    re_path(r'^team/(?P<survey_id>[0-9a-zA-Z]{8})/(?P<team_name>[-\w]{1,64})$', team, name='team'),
    re_path(r'^team/(?P<survey_id>[0-9a-zA-Z]{8})$', team, name='team'),
    re_path(r'^filter/(?P<survey_id>[0-9a-zA-Z]{8})$', filter, name='filter'),
    #re_path(r'^static/(.*)$', 'django.views.static.serve', {'document_root': settings.STATIC_ROOT})
]

if settings.DEBUG:
    # static files (images, css, javascript, etc.)
    #urlpatterns = urlpatterns.append(re_path(r'^media/(?P<path>.*)$', 'django.views.static.serve', {'document_root': settings.MEDIA_ROOT}))
    urlpatterns +=  static(settings.STATIC_URL, document_root=settings.STATIC_ROOT) + static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
