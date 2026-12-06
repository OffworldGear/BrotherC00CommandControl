import urllib.request
import re

try:
    html_alarms = urllib.request.urlopen('http://192.168.86.202/alarm_log', timeout=2).read().decode('utf-8')
    matches = re.finditer(r'<tr[^>]*class=\"[^\"]*alarm_level_[1-4][^\"]*\"[^>]*>\s*<td[^>]*>(.*?)</td>\s*<td[^>]*>(.*?)</td>', html_alarms, re.IGNORECASE | re.DOTALL)
    alarms = []
    for m in matches:
        code = m.group(1).strip()
        msg = m.group(2).strip()
        alarms.append(f"{code} - {msg}")
    print('Alarms found:', alarms)
except Exception as e:
    print('Error:', e)
