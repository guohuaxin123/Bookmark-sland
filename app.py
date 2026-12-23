import os, sqlite3, json, secrets, hashlib, hmac, time, re
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, quote
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError
from html.parser import HTMLParser
from http.cookies import SimpleCookie
from html import escape

ROOT = os.path.dirname(os.path.abspath(__file__))
SUPPORTED_LANGUAGES = ('zh-CN','en','fr','ja','ko')
DEFAULT_GITHUB_REPOSITORY_URL = 'https://github.com/guohuaxin123/Bookmark-sland'
BACKGROUND_DIR = os.path.join(ROOT,'background')
BACKGROUND_TYPES = {
    '.avif':'image/avif', '.gif':'image/gif', '.jpeg':'image/jpeg',
    '.jpg':'image/jpeg', '.png':'image/png', '.webp':'image/webp'
}
MAX_BACKGROUND_BYTES = 12 * 1024 * 1024
EMAIL_LOCAL_RE = re.compile(r"^[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+$")
EMAIL_DOMAIN_LABEL_RE = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?$")
DEFAULT_PREFS = {
    'nickname':'', 'homeTitle':'我的网址导航', 'theme':'system', 'accent':'violet',
    'density':'comfortable', 'columns':'auto', 'cardHover':'soft', 'language':'zh-CN', 'sort':'manual', 'openMode':'new',
    'defaultGroup':'默认分组', 'defaultCategory':'', 'showRecent':True,
    'showFrequent':False, 'showPinned':True, 'searchEngine':'bing'
}

def clean_prefs(data):
    result = dict(DEFAULT_PREFS)
    choices = {
        'theme':('system','light','dark'), 'accent':('violet','blue','green','orange'),
        'density':('comfortable','compact'), 'columns':('auto','2','3','4','5','6'),
        'cardHover':('soft','lift','none'),
        'language':SUPPORTED_LANGUAGES,
        'sort':('manual','name','recent','frequent'), 'openMode':('new','same'),
        'searchEngine':('bing','google','baidu')
    }
    for key, values in choices.items():
        if data.get(key) in values: result[key] = data[key]
    for key in ('nickname','homeTitle','defaultGroup','defaultCategory'):
        if isinstance(data.get(key),str): result[key] = data[key].strip()[:120]
    if not result['homeTitle']: result['homeTitle'] = DEFAULT_PREFS['homeTitle']
    if not result['defaultGroup']: result['defaultGroup'] = DEFAULT_PREFS['defaultGroup']
    for key in ('showRecent','showFrequent','showPinned'):
        if isinstance(data.get(key),bool): result[key] = data[key]
    return result

def clean_github_url(value):
    if not isinstance(value,str): return ''
    try:
        parsed = urlparse(value.strip())
        hostname = parsed.hostname
    except ValueError:
        return ''
    parts = parsed.path.strip('/').split('/')
    if (parsed.scheme != 'https' or hostname != 'github.com'
            or parsed.username or parsed.password or parsed.query or parsed.fragment
            or len(parts) != 2 or not all(parts)):
        return ''
    return 'https://github.com/'+parts[0]+'/'+parts[1]

def normalize_email(value):
    if not isinstance(value,str):
        raise ValueError('请输入有效的邮箱地址')
    email = value.strip().lower()
    if len(email)>254 or email.count('@')!=1:
        raise ValueError('请输入有效的邮箱地址')
    local,domain = email.rsplit('@',1)
    labels = domain.split('.')
    if (not local or len(local)>64 or local.startswith('.') or local.endswith('.')
            or '..' in local or not EMAIL_LOCAL_RE.fullmatch(local)
            or len(labels)<2 or any(not EMAIL_DOMAIN_LABEL_RE.fullmatch(label) for label in labels)):
        raise ValueError('请输入有效的邮箱地址')
    return email

def account_by_identifier(db, identifier):
    identifier = identifier.strip()
    return db.execute('SELECT * FROM users WHERE name=? OR email=?',
                      (identifier,identifier.lower())).fetchone()

def background_image(directory=BACKGROUND_DIR):
    try:
        with os.scandir(directory) as entries:
            candidates = []
            for entry in entries:
                extension = os.path.splitext(entry.name)[1].lower()
                if extension not in BACKGROUND_TYPES or not entry.is_file(follow_symlinks=False):
                    continue
                if entry.stat(follow_symlinks=False).st_size <= MAX_BACKGROUND_BYTES:
                    candidates.append(entry.name)
    except FileNotFoundError:
        return None
    return sorted(candidates,key=str.casefold)[0] if candidates else None

def site_branding():
    repository = os.environ.get('GITHUB_REPOSITORY_URL',DEFAULT_GITHUB_REPOSITORY_URL)
    image = background_image()
    return {
        'githubUrl':clean_github_url(repository),
        'backgroundUrl':'/background/'+quote(image,safe='') if image else None
    }

def registration_enabled():
    return os.environ.get('ALLOW_REGISTRATION','false').strip().lower() in ('1','true','yes','on')

def secure_cookies_enabled():
    return os.environ.get('COOKIE_SECURE','false').strip().lower() in ('1','true','yes','on')

def session_cookie(token, max_age):
    value = f'session={token}; HttpOnly; SameSite=Strict; Path=/; Max-Age={max_age}'
    return value+('; Secure' if secure_cookies_enabled() else '')

def security_headers():
    return {
        'X-Content-Type-Options':'nosniff',
        'X-Frame-Options':'DENY',
        'Referrer-Policy':'strict-origin-when-cross-origin',
        'Permissions-Policy':'camera=(), microphone=(), geolocation=()',
        'Content-Security-Policy':"frame-ancestors 'none'"
    }

DB = os.environ.get('BOOKMARKS_DB', os.path.join(ROOT, 'bookmarks.db'))

def connect():
    db = sqlite3.connect(DB, timeout=10)
    db.row_factory = sqlite3.Row
    db.execute('PRAGMA foreign_keys=ON')
    return db

def init():
    with connect() as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, name TEXT UNIQUE NOT NULL, email TEXT, password TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS sessions(token TEXT PRIMARY KEY, user_id INTEGER REFERENCES users(id), expires INTEGER);
        CREATE TABLE IF NOT EXISTS links(id INTEGER PRIMARY KEY, user_id INTEGER REFERENCES users(id), title TEXT NOT NULL, url TEXT NOT NULL, category TEXT NOT NULL, favorite INTEGER DEFAULT 0);
        CREATE TABLE IF NOT EXISTS preferences (user_id INTEGER PRIMARY KEY REFERENCES users(id), value TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS visits (link_id INTEGER PRIMARY KEY REFERENCES links(id) ON DELETE CASCADE, count INTEGER NOT NULL DEFAULT 0, last_at INTEGER NOT NULL);
        CREATE TABLE IF NOT EXISTS groups (id INTEGER PRIMARY KEY, user_id INTEGER REFERENCES users(id), name TEXT NOT NULL, UNIQUE(user_id,name));
        CREATE TABLE IF NOT EXISTS categories (id INTEGER PRIMARY KEY, user_id INTEGER REFERENCES users(id), group_name TEXT NOT NULL, name TEXT NOT NULL, UNIQUE(user_id,group_name,name));
        """)
        if 'email' not in {r['name'] for r in db.execute('PRAGMA table_info(users)')}:
            db.execute('ALTER TABLE users ADD COLUMN email TEXT')
        db.execute('CREATE UNIQUE INDEX IF NOT EXISTS idx_users_email ON users(email) WHERE email IS NOT NULL')
        if 'group_name' not in {r['name'] for r in db.execute('PRAGMA table_info(links)')}:
            db.execute("ALTER TABLE links ADD COLUMN group_name TEXT NOT NULL DEFAULT '默认分组'")
            for row in db.execute('SELECT id,category FROM links').fetchall():
                parts = row['category'].split(' / ',1)
                if len(parts)==2:
                    db.execute('UPDATE links SET group_name=?,category=? WHERE id=?',(parts[0],parts[1],row['id']))
        if 'position' not in {r['name'] for r in db.execute('PRAGMA table_info(links)')}:
            db.execute('ALTER TABLE links ADD COLUMN position INTEGER NOT NULL DEFAULT 0')
            db.execute('UPDATE links SET position=id')
        db.execute('INSERT OR IGNORE INTO groups(user_id,name) SELECT DISTINCT user_id,group_name FROM links')
        db.execute('INSERT OR IGNORE INTO categories(user_id,group_name,name) SELECT DISTINCT user_id,group_name,category FROM links')

def ensure_category(db, uid, group, category):
    db.execute('INSERT OR IGNORE INTO groups(user_id,name) VALUES (?,?)',(uid,group))
    db.execute('INSERT OR IGNORE INTO categories(user_id,group_name,name) VALUES (?,?,?)',(uid,group,category))

def delete_links(db, uid, ids):
    cursor = db.executemany('DELETE FROM links WHERE id=? AND user_id=?',((link_id,uid) for link_id in ids))
    return cursor.rowcount

def clear_bookmarks(db, uid, password):
    account = db.execute('SELECT password FROM users WHERE id=?',(uid,)).fetchone()
    if not isinstance(password,str) or not account or not verify_password(password,account['password']):
        raise ValueError('当前密码不正确')
    count = db.execute('SELECT COUNT(*) FROM links WHERE user_id=?',(uid,)).fetchone()[0]
    db.execute('DELETE FROM links WHERE user_id=?',(uid,))
    db.execute('DELETE FROM categories WHERE user_id=?',(uid,))
    db.execute('DELETE FROM groups WHERE user_id=?',(uid,))
    return count

def password_hash(password, salt=None):
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac('sha256', password.encode(), salt.encode(), 600000).hex()
    return salt + ':' + digest

def verify_password(password, stored):
    salt, separator, _ = stored.partition(':')
    return bool(separator) and hmac.compare_digest(password_hash(password,salt),stored)

def valid_url(url):
    try:
        p = urlparse(url)
        return p.scheme in ('http','https') and bool(p.hostname) and not any(ord(c)<32 for c in url)
    except ValueError:
        return False

def bookmark_location(folders):
    folders = [folder for folder in folders if folder]
    if len(folders) > 1:
        return folders[0], ' / '.join(folders[1:])
    if folders:
        parts = folders[0].split(' / ',1)
        if len(parts) == 2:
            return parts[0], parts[1]
        return '默认分组', folders[0]
    return '默认分组', '未分类'

def export_bookmarks_html(rows):
    grouped = {}
    for row in rows:
        grouped.setdefault(row['group_name'], {}).setdefault(row['category'], []).append(row)

    parts = ['<!DOCTYPE NETSCAPE-Bookmark-file-1>',
        '<META HTTP-EQUIV="Content-Type" CONTENT="text/html; charset=UTF-8">',
        '<TITLE>Bookmarks</TITLE><H1>Bookmarks</H1><DL><p>']
    for group in sorted(grouped):
        parts.append('<DT><H3>'+escape(group)+'</H3><DL><p>')
        for category in sorted(grouped[group]):
            parts.append('<DT><H3>'+escape(category)+'</H3><DL><p>')
            for row in grouped[group][category]:
                parts.append('<DT><A HREF="'+escape(row['url'],quote=True)+'">'+escape(row['title'])+'</A>')
            parts.append('</DL><p>')
        parts.append('</DL><p>')
    parts.append('</DL><p>')
    return '\n'.join(parts)

def service_json(url, headers, payload):
    req = Request(url, data=json.dumps(payload).encode(), headers={'Content-Type':'application/json', **headers}, method='POST')
    try:
        with urlopen(req, timeout=90) as response:
            return json.load(response)
    except HTTPError as e:
        raise ValueError('服务商返回 HTTP '+str(e.code)) from None
    except (URLError, TimeoutError, OSError):
        raise ValueError('无法连接服务商，请稍后重试') from None

def native_model(data):
    provider = data.get('provider')
    key = str(data.get('key','')).strip()
    model = str(data.get('model','')).strip()
    prompt = str(data.get('prompt',''))
    if not key or not model or len(model)>200 or len(prompt)>100000: raise ValueError('模型配置或请求无效')
    if provider == 'anthropic':
        result = service_json('https://api.anthropic.com/v1/messages',
            {'x-api-key':key,'anthropic-version':'2023-06-01'},
            {'model':model,'max_tokens':1024,'messages':[{'role':'user','content':prompt}]})
        return {'text':'\n'.join(c.get('text','') for c in result.get('content',[]) if c.get('type')=='text')}
    if provider == 'gemini':
        payload = {'contents':[{'role':'user','parts':[{'text':prompt}]}]}
        if data.get('web'): payload['tools'] = [{'google_search':{}}]
        result = service_json('https://generativelanguage.googleapis.com/v1beta/models/'+quote(model,safe='')+':generateContent',
            {'x-goog-api-key':key},payload)
        candidates = result.get('candidates',[])
        parts = candidates[0].get('content',{}).get('parts',[]) if candidates else []
        return {'text':'\n'.join(p.get('text','') for p in parts if not p.get('thought'))}
    raise ValueError('未知模型类型')

def tavily_search(data):
    key = str(data.get('key','')).strip()
    query = str(data.get('query','')).strip()[:500]
    if not key or not query: raise ValueError('请填写搜索密钥和查询')
    result = service_json('https://api.tavily.com/search',{'Authorization':'Bearer '+key},
        {'query':query,'search_depth':'basic','max_results':4,'include_raw_content':True})
    return {'results':[{'title':str(r.get('title',''))[:300], 'url':str(r.get('url',''))[:2000],
        'content':str(r.get('raw_content') or r.get('content',''))[:2500]} for r in result.get('results',[])[:4]]}

class NetscapeParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.stack = []
        self.pending = None
        self.mode = ''
        self.buf = ''
        self.links = []
    def handle_starttag(self, tag, attrs):
        if tag in ('h3','a'):
            self.mode = tag
            self.buf = ''
            self.pending = dict(attrs).get('href','') if tag == 'a' else None
        elif tag == 'dl':
            self.stack.append(self.folder)
            self.folder = None
    def handle_data(self, data):
        if self.mode: self.buf += data
    def handle_endtag(self, tag):
        if tag == self.mode:
            if tag == 'h3':
                self.folder = self.buf.strip()
            elif tag == 'a' and valid_url(self.pending or ''):
                self.links.append({'title': self.buf.strip() or self.pending, 'url': self.pending, 'folders': [x for x in self.stack if x]})
            self.mode = ''
        elif tag == 'dl' and self.stack:
            self.stack.pop()
    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
    folder = None

class Handler(BaseHTTPRequestHandler):
    def reply(self, status, body, kind='application/json; charset=utf-8', cookie=None):
        if not isinstance(body, bytes): body = (json.dumps(body, ensure_ascii=False) if kind.startswith('application/json') else body).encode()
        self.send_response(status)
        self.send_header('Content-Type', kind)
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        for name,value in security_headers().items(): self.send_header(name,value)
        if cookie: self.send_header('Set-Cookie', cookie)
        self.end_headers()
        self.wfile.write(body)

    def user(self, db):
        try:
            c = SimpleCookie(self.headers.get('Cookie',''))
            token = c['session'].value
            return db.execute('SELECT users.id, name FROM sessions JOIN users ON users.id=user_id WHERE token=? AND expires>?', (token,int(time.time()))).fetchone()
        except (KeyError, ValueError): return None

    def do_GET(self):
        path = urlparse(self.path).path
        if path == '/health':
            self.reply(200,{'ok':True})
            return
        static_files = {
            '/':'index.html', '/app.js':'app.js', '/style.css':'style.css',
            **{f'/locales/{language}.json':f'locales/{language}.json' for language in SUPPORTED_LANGUAGES}
        }
        if path in static_files:
            name = static_files[path]
            kind = 'application/json' if name.endswith('.json') else {'index.html':'text/html','app.js':'text/javascript','style.css':'text/css'}[name]
            with open(os.path.join(ROOT,'static',name),'rb') as f: self.reply(200,f.read(),kind+'; charset=utf-8')
            return
        if path.startswith('/background/'):
            filename = background_image()
            if not filename or path != '/background/'+quote(filename,safe=''):
                self.reply(404,{'error':'未找到'}); return
            extension = os.path.splitext(filename)[1].lower()
            with open(os.path.join(BACKGROUND_DIR,filename),'rb') as f:
                self.reply(200,f.read(),BACKGROUND_TYPES[extension])
            return
        with connect() as db:
            u = self.user(db)
            if path == '/api/state':
                branding = site_branding()
                if not u:
                    self.reply(200, {'user':None,'setup':not bool(db.execute('SELECT 1 FROM users LIMIT 1').fetchone()),'branding':branding})
                else:
                    links = [dict(r) for r in db.execute('SELECT links.id,title,url,category,group_name,favorite,position,COALESCE(visits.count,0) AS visit_count,COALESCE(last_at,0) AS last_at FROM links LEFT JOIN visits ON visits.link_id=links.id WHERE user_id=? ORDER BY position,id',(u['id'],))]
                    groups = [r['name'] for r in db.execute('SELECT name FROM groups WHERE user_id=? ORDER BY name',(u['id'],))]
                    categories = [dict(r) for r in db.execute('SELECT group_name,name FROM categories WHERE user_id=? ORDER BY name',(u['id'],))]
                    pref = db.execute('SELECT value FROM preferences WHERE user_id=?',(u['id'],)).fetchone()
                    prefs = clean_prefs(json.loads(pref['value']) if pref else {})
                    self.reply(200, {'user':u['name'],'links':links,'groups':groups,'categories':categories,'preferences':prefs,'branding':branding})
            elif path == '/api/export' and u:
                rows = db.execute('SELECT title,url,category,group_name FROM links WHERE user_id=? ORDER BY category,title',(u['id'],)).fetchall()
                self.reply(200,export_bookmarks_html(rows),'text/html; charset=utf-8')
            else: self.reply(404,{'error':'未找到或尚未登录'})

    def do_POST(self):
        path = urlparse(self.path).path
        try:
            size = int(self.headers.get('Content-Length','0'))
            if size > 8_000_000: raise ValueError('文件过大')
            data = json.loads(self.rfile.read(size))
            with connect() as db:
                if path in ('/api/login','/api/setup','/api/register'):
                    if path == '/api/register' and not registration_enabled():
                        raise ValueError('注册功能已关闭')
                    name = str(data.get('name','')).strip()
                    password = str(data.get('password',''))
                    if not name or len(name)>80 or len(password)<8: raise ValueError('请输入用户名和至少 8 位密码')
                    if path in ('/api/setup','/api/register'):
                        if '@' in name: raise ValueError('用户名不能包含 @')
                        email = normalize_email(data.get('email'))
                        if db.execute('SELECT 1 FROM users WHERE email=?',(email,)).fetchone():
                            raise ValueError('邮箱已被使用')
                        if db.execute('SELECT 1 FROM users WHERE lower(name)=?',(email,)).fetchone():
                            raise ValueError('邮箱已被使用')
                    if path in ('/api/setup','/api/register'):
                        if path == '/api/setup' and db.execute('SELECT 1 FROM users LIMIT 1').fetchone():
                            raise ValueError('账户已创建')
                        if db.execute('SELECT 1 FROM users WHERE name=?',(name,)).fetchone():
                            raise ValueError('用户名已存在')
                        try:
                            db.execute('INSERT INTO users(name,email,password) VALUES (?,?,?)',
                                       (name,email,password_hash(password)))
                        except sqlite3.IntegrityError:
                            if db.execute('SELECT 1 FROM users WHERE name=?',(name,)).fetchone():
                                raise ValueError('用户名已存在') from None
                            if db.execute('SELECT 1 FROM users WHERE email=?',(email,)).fetchone():
                                raise ValueError('邮箱已被使用') from None
                            raise
                        user_id = db.execute('SELECT id FROM users WHERE name=?',(name,)).fetchone()['id']
                        prefs = clean_prefs({'language':data.get('language')})
                        db.execute('INSERT INTO preferences(user_id,value) VALUES (?,?)',(user_id,json.dumps(prefs,ensure_ascii=False)))
                    u = account_by_identifier(db,name)
                    if not u or not verify_password(password,u['password']):
                        self.reply(401,{'error':'用户名或邮箱与密码不匹配'}); return
                    token = secrets.token_urlsafe(32)
                    db.execute('DELETE FROM sessions WHERE expires<?',(int(time.time()),))
                    db.execute('INSERT INTO sessions VALUES (?,?,?)',(token,u['id'],int(time.time())+86400*7))
                    self.reply(200,{'ok':True},cookie=session_cookie(token,604800))
                    return
                u = self.user(db)
                if not u: self.reply(401,{'error':'请先登录'}); return
                uid = u['id']
                if path == '/api/logout':
                    c = SimpleCookie(self.headers.get('Cookie',''))
                    db.execute('DELETE FROM sessions WHERE token=?',(c['session'].value,))
                    self.reply(200,{'ok':True},cookie=session_cookie('',0))
                elif path == '/api/ai/native':
                    self.reply(200,native_model(data))
                elif path == '/api/ai/search':
                    self.reply(200,tavily_search(data))
                elif path == '/api/preferences':
                    prefs = clean_prefs(data)
                    db.execute('INSERT OR REPLACE INTO preferences(user_id,value) VALUES (?,?)',(uid,json.dumps(prefs,ensure_ascii=False)))
                    self.reply(200,{'preferences':prefs})
                elif path == '/api/visit':
                    link_id = data.get('id')
                    if db.execute('SELECT 1 FROM links WHERE id=? AND user_id=?',(link_id,uid)).fetchone():
                        db.execute('INSERT INTO visits(link_id,count,last_at) VALUES (?,1,?) ON CONFLICT(link_id) DO UPDATE SET count=count+1,last_at=excluded.last_at',(link_id,int(time.time()*1000)))
                    self.reply(200,{'ok':True})
                elif path == '/api/reorder':
                    ids = data.get('ids',[])
                    if not isinstance(ids,list) or len(ids)>10000 or len(set(ids))!=len(ids): raise ValueError('排序无效')
                    for index, link_id in enumerate(ids):
                        db.execute('UPDATE links SET position=? WHERE id=? AND user_id=?',(index,link_id,uid))
                    self.reply(200,{'ok':True})
                elif path == '/api/save':
                    title,url,category = (str(data.get(k,'')).strip() for k in ('title','url','category'))
                    if not title or not valid_url(url): raise ValueError('请填写标题和有效的 HTTP(S) 网址')
                    group = str(data.get('group','')).strip()[:120] or '默认分组'
                    category = category[:120] or '未分类'
                    ensure_category(db,uid,group,category)
                    values = (title[:300],url[:4000],category,group,int(bool(data.get('favorite'))))
                    if data.get('id'):
                        db.execute('UPDATE links SET title=?,url=?,category=?,group_name=?,favorite=? WHERE id=? AND user_id=?',values+(data['id'],uid))
                    else:
                        cursor = db.execute('INSERT INTO links(title,url,category,group_name,favorite,user_id) VALUES (?,?,?,?,?,?)',values+(uid,))
                        db.execute('UPDATE links SET position=? WHERE id=?',(cursor.lastrowid,cursor.lastrowid))
                    self.reply(200,{'ok':True})
                elif path == '/api/delete':
                    db.execute('DELETE FROM links WHERE id=? AND user_id=?',(data.get('id'),uid))
                    self.reply(200,{'ok':True})
                elif path == '/api/delete-batch':
                    ids = data.get('ids')
                    if not isinstance(ids,list) or len(ids)>10000 or any(type(link_id) is not int or link_id<1 for link_id in ids):
                        raise ValueError('批量删除请求无效')
                    if len(set(ids)) != len(ids): raise ValueError('批量删除请求包含重复网址')
                    self.reply(200,{'deleted':delete_links(db,uid,ids)})
                elif path == '/api/clear-bookmarks':
                    self.reply(200,{'deleted':clear_bookmarks(db,uid,data.get('password'))})
                elif path == '/api/taxonomy':
                    action = data.get('action')
                    kind = data.get('kind')
                    old_group = str(data.get('oldGroup','')).strip()
                    old_name = str(data.get('oldName','')).strip()
                    group = str(data.get('group','')).strip()
                    name = str(data.get('name','')).strip()
                    if kind not in ('group','category') or action not in ('save','delete'):
                        raise ValueError('操作无效')
                    if action == 'save' and (not group or len(group)>120 or (kind=='category' and (not name or len(name)>120))):
                        raise ValueError('请填写有效的分组和分类名称')
                    if kind == 'group':
                        if action == 'delete':
                            if db.execute('SELECT 1 FROM categories WHERE user_id=? AND group_name=?',(uid,old_group)).fetchone():
                                raise ValueError('请先移动或删除分组内的分类')
                            db.execute('DELETE FROM groups WHERE user_id=? AND name=?',(uid,old_group))
                        else:
                            if group != old_group and db.execute('SELECT 1 FROM groups WHERE user_id=? AND name=?',(uid,group)).fetchone():
                                raise ValueError('分组名称已存在')
                            db.execute('INSERT OR IGNORE INTO groups(user_id,name) VALUES (?,?)',(uid,group))
                            if old_group and old_group != group:
                                db.execute('UPDATE categories SET group_name=? WHERE user_id=? AND group_name=?',(group,uid,old_group))
                                db.execute('UPDATE links SET group_name=? WHERE user_id=? AND group_name=?',(group,uid,old_group))
                                db.execute('DELETE FROM groups WHERE user_id=? AND name=?',(uid,old_group))
                    else:
                        if action == 'delete':
                            if db.execute('SELECT 1 FROM links WHERE user_id=? AND group_name=? AND category=?',(uid,old_group,old_name)).fetchone():
                                raise ValueError('请先移动分类内的网址')
                            db.execute('DELETE FROM categories WHERE user_id=? AND group_name=? AND name=?',(uid,old_group,old_name))
                        else:
                            if (group,name)!=(old_group,old_name) and db.execute('SELECT 1 FROM categories WHERE user_id=? AND group_name=? AND name=?',(uid,group,name)).fetchone():
                                raise ValueError('目标分组中已有此分类')
                            ensure_category(db,uid,group,name)
                            if old_group and old_name and (group,name)!=(old_group,old_name):
                                db.execute('UPDATE links SET group_name=?,category=? WHERE user_id=? AND group_name=? AND category=?',(group,name,uid,old_group,old_name))
                                db.execute('DELETE FROM categories WHERE user_id=? AND group_name=? AND name=?',(uid,old_group,old_name))
                    self.reply(200,{'ok':True})
                elif path == '/api/import':
                    parser = NetscapeParser()
                    parser.feed(str(data.get('html','')))
                    existing = {r[0] for r in db.execute('SELECT url FROM links WHERE user_id=?',(uid,))}
                    count = 0
                    ids = []
                    for link in parser.links:
                        if link['url'] in existing: continue
                        group, category = bookmark_location(link['folders'])
                        group, category = group[:120], category[:120]
                        group, category = group or '默认分组', category or '未分类'
                        ensure_category(db,uid,group,category)
                        cursor = db.execute('INSERT INTO links(user_id,title,url,category,group_name) VALUES (?,?,?,?,?)',(uid,link['title'][:300],link['url'][:4000],category,group))
                        db.execute('UPDATE links SET position=? WHERE id=?',(cursor.lastrowid,cursor.lastrowid))
                        ids.append(cursor.lastrowid)
                        existing.add(link['url']); count += 1
                    self.reply(200,{'count':count,'ids':ids})
                else: self.reply(404,{'error':'未找到'})
        except (ValueError, TypeError, json.JSONDecodeError) as e:
            self.reply(400,{'error':str(e) or '请求无效'})

if __name__ == '__main__':
    init()
    host = os.environ.get('HOST') or '127.0.0.1'
    port = int(os.environ.get('PORT','8080'))
    print(f'收藏导航已启动 http://{host}:{port}', flush=True)
    ThreadingHTTPServer((host,port),Handler).serve_forever()
