"""Explicit website shortcuts only. No URLs from model output or screen text."""
import os
import re

YOUTUBE='https://www.youtube.com/'

def youtube(text):
    return bool(re.fullmatch(
        r'(?:(?:desktop task|new task|automate)[,.: ]+)?(?:please\s+)?'
        r'(?:(?:can|could|would) you\s+)?(?:please\s+)?'
        r'(?:open(?: up)?|go to|launch|show me|bring up|start)\s+'
        r'(?:(?:a |another |one |the )?(?:new )?tab (?:for|with|on) |(?:a |another |one |the )?(?:new )?)'
        r'(?:www\.)?(?:you+\s*tu+be|youutbe|youtbe)(?:\.com)?(?: tab)?'
        r'(?:\s+(?:for me|please|in (?:a |another |the )?(?:new )?tab|in (?:my |the )?browser))*[.!?]*',
        ' '.join(text.split()), re.I))

def open_youtube():
    os.startfile(YOUTUBE)


from dataclasses import dataclass,replace
from urllib.parse import quote_plus,parse_qs,urlsplit,unquote
from pathlib import Path

# Only public, fixed destinations. User text is encoded as a single query value.
SITES={
 'youtube':('www.youtube.com','/results?search_query='),
 'google':('www.google.com','/search?q='),
 'google maps':('www.google.com','/maps/search/?api=1&query='),
 'bing':('www.bing.com','/search?q='),
 'duckduckgo':('duckduckgo.com','/?q='),
 'wikipedia':('en.wikipedia.org','/w/index.php?search='),
 'github':('github.com','/search?q='),
 'reddit':('www.reddit.com','/search/?q='),
 'amazon':('www.amazon.com','/s?k='),
 'ebay':('www.ebay.com','/sch/i.html?_nkw='),
 'stackoverflow':('stackoverflow.com','/search?q='),
 'youtube music':('music.youtube.com','/search?q='),
}
# Home pages by spoken name. Fixed here, so a page address is never guessed or taken from the screen.
HOMES={
 'ign':'www.ign.com','netflix':'www.netflix.com','twitch':'www.twitch.tv','gmail':'mail.google.com','google mail':'mail.google.com',
 'google drive':'drive.google.com','google docs':'docs.google.com','google sheets':'sheets.google.com','google calendar':'calendar.google.com',
 'google photos':'photos.google.com','google translate':'translate.google.com','google news':'news.google.com',
 'facebook':'www.facebook.com','instagram':'www.instagram.com','twitter':'x.com','tiktok':'www.tiktok.com','tik tok':'www.tiktok.com',
 'linkedin':'www.linkedin.com','pinterest':'www.pinterest.com','whatsapp':'web.whatsapp.com','discord':'discord.com','spotify':'open.spotify.com',
 'soundcloud':'soundcloud.com','outlook':'outlook.live.com','yahoo':'www.yahoo.com','chatgpt':'chatgpt.com','chat gpt':'chatgpt.com','claude':'claude.ai',
 'espn':'www.espn.com','cnn':'www.cnn.com','bbc':'www.bbc.com','bbc news':'www.bbc.com','fox news':'www.foxnews.com','new york times':'www.nytimes.com',
 'the verge':'www.theverge.com','polygon':'www.polygon.com','kotaku':'kotaku.com','gamespot':'www.gamespot.com','imdb':'www.imdb.com',
 'rotten tomatoes':'www.rottentomatoes.com','hulu':'www.hulu.com','disney plus':'www.disneyplus.com','prime video':'www.primevideo.com',
 'steam store':'store.steampowered.com','epic games store':'store.epicgames.com','fab':'www.fab.com','artstation':'www.artstation.com',
 'sketchfab':'sketchfab.com','itch io':'itch.io','walmart':'www.walmart.com','best buy':'www.bestbuy.com','etsy':'www.etsy.com','paypal':'www.paypal.com',
}
NAMES='|'.join(re.escape(n) for n in sorted(SITES,key=len,reverse=True))
TAB=r'(?:\s+tab)?(?:\s+(?:that\s+)?(?:you|it|we|i)\s+(?:just\s+)?opened)?'
GO=r'(?:go (?:back )?to|switch (?:back )?to|return to|open(?: up)?|launch|bring up|pull up|use|on|in)'
SEARCH=r'(?:search(?: for)?|look up|find)'

@dataclass(frozen=True)
class Request:
    site:str
    query:str=''
    fresh:bool=False
    browser:str=''
    @property
    def url(self):
        host,path=SITES[self.site]
        home='/maps/' if self.site=='google maps' else '/'
        return 'https://'+host+(path+quote_plus(self.query) if self.query else home)

BROWSERS=dict(chrome='chrome',edge='msedge',firefox='firefox',brave='brave',vivaldi='vivaldi',opera='opera')
IN_BROWSER=r'(?:in|on|using|with) (?:my |the |a |a new )?(?:(?:google |microsoft )?(?:'+'|'.join(BROWSERS)+r')|(?:web )?browser)(?: (?:browser|tab|window))?'

DOMAIN=r'(?:[a-z0-9-]+(?:\.| dot ))+[a-z]{2,}'
# "open notes.txt" is a file, not a page.
FILES=re.compile(r'\.(?:txt|docx?|xlsx?|pptx?|pdf|png|jpe?g|gif|mp[34]|wav|zip|exe|py|js|cpp|cs|h|json|csv|html?|blend|fbx|uasset|umap|psd|bat|cmd|ps1|lnk)$')
PLACE=re.compile(r'(?:open|launch|go to|visit|navigate to|get on|pull up|bring up|load)(?: up)? (?:the |my )?((?:web ?site|site|web ?page) )?'
                 r'('+DOMAIN+r"|[a-z0-9][\w .&'+-]{0,38}?)((?: (?:web ?site|site|web ?page|home ?page|page|for me|please|now|again))*)(?: ("+IN_BROWSER+r'))?',re.I)

@dataclass(frozen=True)
class Home:
    """A page asked for by name. host is '' when a website was asked for and its address is unknown."""
    name:str
    host:str
    browser:str=''
    site:bool=False

STORES=('walmart','best buy')    # "I need to go to Walmart" is usually about the shop.

def address(name):
    """The fixed host for a spoken site name or a spoken address, else ''."""
    name=' '.join(name.casefold().split()).strip(' .!?,')
    if name in HOMES:return HOMES[name]
    if name in SITES:return SITES[name][0]
    if re.fullmatch(DOMAIN,name):
        host=name.replace(' dot ','.')
        return '' if FILES.search(host) else host
    return ''

def home(text):
    """'open IGN', 'go to the IGN.com website', 'open the BBC site in Chrome'. None for everything else."""
    from plugins.task_plan import spoken_goal
    m=PLACE.fullmatch(spoken_goal(text).strip(' .!?'))
    if not m:return None
    name=m[2].casefold().strip()
    said=bool(m[1] or re.search(r'site|web ?page|home ?page',m[3] or '',re.I))
    host=address(name)
    if not host and (not said or FILES.search(name) or re.match(r'(?:this|that|these|those|it|same|other|next|last|previous|first|second|third|a|an|new|your|some)\b',name)):return None
    browser=next((n for n in BROWSERS if n in (m[4] or '').casefold()),'')
    return Home(name,host,browser,said)

def exe(browser):
    """The installed program for a spoken browser name, from the Windows App Paths list."""
    import winreg
    for hive in (winreg.HKEY_CURRENT_USER,winreg.HKEY_LOCAL_MACHINE):
        try:path=winreg.QueryValue(hive,'Software\\Microsoft\\Windows\\CurrentVersion\\App Paths\\'+BROWSERS[browser]+'.exe').strip('"')
        except (OSError,KeyError):continue
        if Path(path).is_file():return path
    return ''

def launch(url,browser=''):
    """Open a page in the browser that was named, else the default one."""
    path=exe(browser) if browser else ''
    if browser and not path:raise RuntimeError('I could not find '+browser.title()+' on this PC.')
    if path:
        import subprocess
        subprocess.Popen([path,url],cwd=str(Path(path).parent))
    else:os.startfile(url)

def default():
    """Spoken name of the default browser."""
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,r'Software\Microsoft\Windows\Shell\Associations\UrlAssociations\https\UserChoice') as k:
            prog=winreg.QueryValueEx(k,'ProgId')[0].casefold()
    except OSError:prog=''
    return next((n for n in BROWSERS if n in prog),'chrome')

def parse(text,context=''):
    from plugins.task_plan import spoken_goal
    text=spoken_goal(text)
    text=re.sub(r'\byou\s+tube\b','YouTube',text,flags=re.I)
    text=re.sub(r'\b(git hub|duck ?duck ?go|stack overflow)\b',lambda m:m[0].replace(' ',''),text,flags=re.I)
    text=re.sub(r'^(?:and |then |now )+','',text,flags=re.I)
    if youtube(text):return Request('youtube',fresh=bool(re.match(r'^(open|launch|start)',text,re.I)))
    # "Open YouTube in Chrome, search ..." names a browser as well as a site.
    site=rf'(?:the |my |a |a new )?(?:{NAMES})(?:\.com)?(?: tab)?'
    named=re.fullmatch(rf'({GO} {site}) ({IN_BROWSER})((?:[,. ]+.+)?)',text,re.I) or re.fullmatch(rf'(.+ (?:on|in|using) {site}) ({IN_BROWSER})()',text,re.I)
    if named:
        req=parse(named[1]+named[3],context)
        if req:return replace(req,browser=next((n for n in BROWSERS if n in named[2].casefold()),''))
    # An explicit destination takes precedence over the last conversation turn.
    target=rf'(?:the |my |a |a new )?({NAMES})(?:\.com)?{TAB}'
    for pattern in [
        rf'{GO} {target}[,. ]+(?:(?:and |then |and then )+)?{SEARCH} (.+)',
        rf'search (?:on |in )?{target} (?:for )?(.+)',
        rf'{SEARCH} (.+?) (?:on|in|using) {target}',
        rf'{GO} {target}',
    ]:
        match=re.fullmatch(pattern,text,re.I)
        if not match:continue
        parts=match.groups()
        if pattern.startswith(SEARCH):parts=parts[::-1]
        site=parts[0].lower()
        query=parts[1] if len(parts)>1 else ''
        if query and re.search(r'\b(?:and then|then (?:click|play|open))\b',query,re.I):return None
        return Request(site,query,not query and text.lower().startswith(('open','launch')))
    if re.match(r'find (?:the |a )?.*(?:button|field|menu|checkbox|tab)$',text,re.I):return None
    if re.match(r'search (?:here|this (?:app|site|page|window))\b',text,re.I):return None
    if context in SITES:
        m=re.fullmatch(rf'(?:(?:{GO} (?:the |that )?tab{TAB}|go back there)[, ]+(?:and )?)?{SEARCH} (?:there for )?(.+)',text,re.I)
        if m and not re.search(r'\b(?:on|in|using) (?:my |the )?\w+(?: app| website| tab)?$',m[1],re.I):
            return Request(context,m[1])
    return None

def current(desk):
    from plugins import memory
    site=memory.last_site()
    return site if site in SITES else ''

def browser_windows():
    from plugins import guide,discovery
    browsers={'chrome','msedge','brave','firefox','vivaldi','opera'}
    return [w for w in guide.choices() if Path(discovery.identity(w['pid'])[0]).stem.lower() in browsers]

def matches(req,w):
    title=re.sub(r' - (?:Google Chrome|Microsoft Edge|Brave|Mozilla Firefox).*$', '',w['title'],flags=re.I)
    return bool(re.search(r'\b'+re.escape(req.site)+r'\b',title,re.I))

def candidate(req,remembered,windows):
    previous=next((w for w in windows if (w['handle'],w['pid'])==remembered),None)
    hits=[w for w in windows if matches(req,w)]
    if hits:
        from plugins import guide
        if hits[0]['handle']==guide.api.GetForegroundWindow():return hits[0]
    if previous:return previous
    if len(hits)>1:
        from plugins import guide
        if hits[0]['handle']!=guide.api.GetForegroundWindow():
            raise RuntimeError('Multiple matching windows. Select the intended tab and retry.')
    if hits:return hits[0]
    # The title normally names only the selected tab. Check the active
    # browser's tab strip before asking Windows for a new tab.
    if windows:
        from plugins import guide
        foreground=guide.api.GetForegroundWindow()
        return next((w for w in windows if w['handle']==foreground),None)
    return None

def document_matches(page,host,req=None):
    """Check the address of the selected document, including supported redirects."""
    try:
        url=urlsplit(page.get('value') or '')
        if url.scheme!='https' or not url.hostname or url.hostname.removeprefix('www.')!=host.lower().removeprefix('www.'):
            return False
    except ValueError:return False
    if not req or not req.query:return True
    title=(page.get('name') or '').casefold()
    query=req.query.casefold()
    if req.site=='wikipedia' and url.path.startswith('/wiki/'):
        article=unquote(url.path[6:]).replace('_',' ').casefold()
        return query==article and title.startswith(article)
    target=urlsplit(req.url)
    if url.path!=target.path:return False
    args=parse_qs(url.query)
    if not all(args.get(k)==v for k,v in parse_qs(target.query).items()):return False
    return query in title or (req.site=='github' and 'search results' in title and 'github' in title)

UNSENT=('Multiple matching tabs','Select the intended browser tab','Address bar unavailable','The selected tab is on a different site')

def landed(page,host,req=None):
    """A settled page after a redirect: gmail.com becomes mail.google.com, Maps rewrites its search address."""
    from urllib.parse import unquote_plus
    try:url=urlsplit(page.get('value') or '')
    except ValueError:return False
    if url.scheme!='https' or not url.hostname:return False
    if not req or not req.query:return True
    base='.'.join(host.lower().split('.')[-2:])
    return (url.hostname==base or url.hostname.endswith('.'+base)) and not url.path.startswith('/sorry') and \
        req.query.casefold() in unquote_plus(url.path+'?'+url.query+' '+(page.get('name') or '')).casefold()

def navigate(req,remembered,stop,verified=None):
    from plugins import guide
    from plugins import discovery
    windows=browser_windows()
    if req.browser:windows=[w for w in windows if Path(discovery.identity(w['pid'])[0]).stem.lower()==BROWSERS[req.browser]]
    try:win=candidate(req,remembered,windows)
    except RuntimeError:win=None         # Several windows fit. A new tab is always the right one.
    if stop.is_set():return 'Stopped.'
    if not win:
        launch(req.url,req.browser)
        return 'Requested '+req.site+' in your '+(req.browser.title() if req.browser else 'default')+' browser. No matching tab was identified.'
    guide.valid(win,True)
    guide.window_action(win,'Focus')
    data=dict(window={k:win[k] for k in ('pid','handle')},site=req.site,host=SITES[req.site][0],url=req.url if req.query else '')
    try:result=guide.bridge(dict(data,action='browser'),stop)['result']
    except RuntimeError as exc:
        # These are raised before anything is submitted, so a new tab cannot repeat a search.
        if not str(exc).startswith(UNSENT) or stop.is_set():raise
        result='MISSING'
    if verified and result in ('ARTICLE','VERIFIED') and not stop.is_set():
        current=guide.identity(win['handle'])
        if current['pid']==win['pid'] and guide.api.GetForegroundWindow()==win['handle']:
            verified(current)
    if result=='ARTICLE':return 'Verified Wikipedia article for '+req.query
    if result=='VERIFIED':return 'Verified search page on '+req.site+' for '+req.query
    if result=='UNVERIFIED':return 'Submitted search on '+req.site+' for '+req.query+'. Could not verify the results page.'
    if result=='OK':return ('Submitted search on '+req.site+' for '+req.query if req.query else 'Focused '+req.site+'.')
    if result=='MISSING' and not stop.is_set():
        launch(req.url,req.browser)
        return 'Requested '+req.site+' in your default browser. The previous tab was unavailable.'
    return result[:170] or 'Unable to verify the browser tab. Select the tab and retry.'
