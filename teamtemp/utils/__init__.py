from __future__ import absolute_import
import string
import random
from six.moves import range

def random_string(length):
    chars = string.ascii_letters + string.digits
    return ''.join(random.choice(chars) for x in range(length))
