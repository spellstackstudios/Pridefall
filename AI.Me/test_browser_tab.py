import subprocess,tempfile,time,threading,os
from unittest.mock import patch
from plugins import websites as web,guide
with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
    proc=subprocess.Popen([r'C:\Program Files\Google\Chrome\Application\chrome.exe','--user-data-dir='+td,'--no-first-run','--no-default-browser-check','--disable-background-networking','--host-resolver-rules=MAP * ~NOTFOUND','--force-renderer-accessibility','https://other.invalid/','https://www.youtube.com/'])
    try:
        time.sleep(3)
        wins=[w for w in guide.choices() if w['pid']==proc.pid]
        print('test windows',wins,flush=True)
        assert len(wins)==1
        w=wins[0]
        with patch.object(web,'browser_windows',return_value=wins),patch('os.startfile') as opened:
            result=web.navigate(web.parse('Go to the YouTube tab you just opened and search Kendrick Lamar'),(w['handle'],w['pid']),threading.Event())
            print(result,flush=True)
            opened.assert_not_called()
            assert result.startswith('Submitted') and 'Could not verify' in result
            time.sleep(.65)
            print('After submit',guide.identity(w['handle'])['title'])
            assert 'youtube.com' in guide.identity(w['handle'])['title'].lower()
    finally:
        for w in guide.choices():
            if w['pid']==proc.pid:guide.api.PostMessageW(w['handle'],16,0,0)
        proc.wait(timeout=8)
