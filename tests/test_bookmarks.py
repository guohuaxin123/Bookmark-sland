import io
import json
import os
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from app import Handler, NetscapeParser, SUPPORTED_LANGUAGES, account_by_identifier, background_image, bookmark_location, clean_github_url, clean_prefs, clear_bookmarks, delete_links, export_bookmarks_html, init, normalize_email, password_hash, registration_enabled, secure_cookies_enabled, security_headers, session_cookie


class BookmarkExportTests(unittest.TestCase):
    def test_export_round_trips_nested_group_and_category(self):
        rows = [{
            'group_name': 'Research / Work',
            'category': 'AI & ML',
            'title': 'Docs <home>',
            'url': 'https://example.com/?a=1&b=2',
        }]

        html = export_bookmarks_html(rows)
        parser = NetscapeParser()
        parser.feed(html)

        self.assertEqual(len(parser.links), 1)
        link = parser.links[0]
        self.assertEqual(link['folders'], ['Research / Work', 'AI & ML'])
        self.assertEqual(bookmark_location(link['folders']), ('Research / Work', 'AI & ML'))
        self.assertEqual(link['title'], 'Docs <home>')
        self.assertEqual(link['url'], 'https://example.com/?a=1&b=2')

    def test_import_maps_existing_bookmark_folder_depths(self):
        self.assertEqual(bookmark_location([]), ('默认分组', '未分类'))
        self.assertEqual(bookmark_location(['Reading']), ('默认分组', 'Reading'))
        self.assertEqual(bookmark_location(['Old Group / Old Category']), (
            'Old Group', 'Old Category'))
        self.assertEqual(bookmark_location(['Bookmarks bar', 'Reading', 'Python']), (
            'Bookmarks bar', 'Reading / Python'))


class BulkDeleteTests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(':memory:')
        self.db.row_factory = sqlite3.Row
        self.db.execute('PRAGMA foreign_keys=ON')
        self.db.executescript("""
            CREATE TABLE users(id INTEGER PRIMARY KEY, password TEXT);
            CREATE TABLE links(id INTEGER PRIMARY KEY, user_id INTEGER);
            CREATE TABLE visits(link_id INTEGER PRIMARY KEY REFERENCES links(id) ON DELETE CASCADE);
            CREATE TABLE groups(user_id INTEGER, name TEXT);
            CREATE TABLE categories(user_id INTEGER, group_name TEXT, name TEXT);
            INSERT INTO users VALUES (1, 'pending');
            INSERT INTO links VALUES (1,1),(2,1),(3,2);
            INSERT INTO visits VALUES (1),(2),(3);
            INSERT INTO groups VALUES (1,'Work'),(2,'Personal');
            INSERT INTO categories VALUES (1,'Work','Code'),(2,'Personal','Read');
        """)
        self.db.execute('UPDATE users SET password=? WHERE id=1',(password_hash('test-password'),))

    def tearDown(self):
        self.db.close()

    def test_delete_selected_links_is_scoped_to_account(self):
        self.assertEqual(delete_links(self.db, 1, [1, 3]), 1)
        self.assertEqual([tuple(row) for row in self.db.execute('SELECT id FROM links ORDER BY id')], [(2,), (3,)])
        self.assertEqual([tuple(row) for row in self.db.execute('SELECT link_id FROM visits ORDER BY link_id')], [(2,), (3,)])

    def test_clear_removes_account_links_and_taxonomy_only(self):
        self.assertEqual(clear_bookmarks(self.db, 1, 'test-password'), 2)
        self.assertEqual([tuple(row) for row in self.db.execute('SELECT id FROM links')], [(3,)])
        self.assertEqual([tuple(row) for row in self.db.execute('SELECT link_id FROM visits')], [(3,)])
        self.assertEqual([tuple(row) for row in self.db.execute('SELECT user_id FROM groups')], [(2,)])
        self.assertEqual([tuple(row) for row in self.db.execute('SELECT user_id FROM categories')], [(2,)])

    def test_clear_rejects_incorrect_password_without_deleting_data(self):
        with self.assertRaisesRegex(ValueError,'当前密码不正确'):
            clear_bookmarks(self.db, 1, 'wrong-password')
        self.assertEqual([tuple(row) for row in self.db.execute('SELECT id FROM links ORDER BY id')], [(1,), (2,), (3,)])
        self.assertEqual([tuple(row) for row in self.db.execute('SELECT user_id FROM groups ORDER BY user_id')], [(1,), (2,)])


class PreferenceTests(unittest.TestCase):
    def test_card_hover_preference_accepts_known_modes_and_defaults_safely(self):
        self.assertEqual(clean_prefs({})['cardHover'], 'soft')
        self.assertEqual(clean_prefs({'cardHover':'lift'})['cardHover'], 'lift')
        self.assertEqual(clean_prefs({'cardHover':'none'})['cardHover'], 'none')
        self.assertEqual(clean_prefs({'cardHover':'unknown'})['cardHover'], 'soft')

    def test_language_preference_accepts_supported_languages_and_defaults_safely(self):
        self.assertEqual(SUPPORTED_LANGUAGES, ('zh-CN','en','fr','ja','ko'))
        for language in SUPPORTED_LANGUAGES:
            self.assertEqual(clean_prefs({'language':language})['language'], language)
        self.assertEqual(clean_prefs({'language':'unsupported'})['language'], 'zh-CN')

class AccountTests(unittest.TestCase):
    def test_email_is_normalized_and_validated(self):
        self.assertEqual(normalize_email('  Alice+work@Example.COM '),'alice+work@example.com')
        for invalid in ('', 'alice', 'alice@localhost', 'alice..work@example.com',
                        '.alice@example.com', 'alice@-example.com', 'alice@example-.com'):
            with self.subTest(email=invalid):
                with self.assertRaisesRegex(ValueError,'有效的邮箱'):
                    normalize_email(invalid)

    def test_login_identifier_matches_username_or_case_insensitive_email(self):
        db=sqlite3.connect(':memory:')
        db.row_factory=sqlite3.Row
        db.execute('CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT UNIQUE, email TEXT, password TEXT)')
        db.execute('INSERT INTO users VALUES (1,?,?,?)',('legacy-user',None,'hash'))
        db.execute('INSERT INTO users VALUES (2,?,?,?)',('new-user','new@example.com','hash'))
        self.assertEqual(account_by_identifier(db,'legacy-user')['id'],1)
        self.assertEqual(account_by_identifier(db,'NEW@Example.com')['id'],2)
        self.assertIsNone(account_by_identifier(db,'missing@example.com'))
        db.close()

    def test_init_migrates_existing_users_without_changing_their_login(self):
        with tempfile.TemporaryDirectory() as directory:
            database=os.path.join(directory,'bookmarks.db')
            db=sqlite3.connect(database)
            db.execute('CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT UNIQUE NOT NULL, password TEXT NOT NULL)')
            db.execute('INSERT INTO users VALUES (1,?,?)',('old-user','hash'))
            db.commit()
            db.close()
            with patch('app.DB',database):
                init()
                db=sqlite3.connect(database)
                db.row_factory=sqlite3.Row
                user=account_by_identifier(db,'old-user')
                self.assertEqual(user['name'],'old-user')
                self.assertIsNone(user['email'])
                self.assertIn('email',{row['name'] for row in db.execute('PRAGMA table_info(users)')})
                db.close()

    def test_setup_and_login_accept_email_or_username(self):
        class CaptureHandler(Handler):
            def reply(self,status,body,*args,**kwargs):
                self.response=(status,body,kwargs.get('cookie'))

        def request(path,payload):
            handler=CaptureHandler.__new__(CaptureHandler)
            body=json.dumps(payload).encode()
            handler.path=path
            handler.headers={'Content-Length':str(len(body))}
            handler.rfile=io.BytesIO(body)
            handler.do_POST()
            return handler.response

        with tempfile.TemporaryDirectory() as directory:
            with patch('app.DB',os.path.join(directory,'bookmarks.db')), \
                    patch.dict(os.environ,{'ALLOW_REGISTRATION':'true'}):
                init()
                credentials={'name':'island-user','email':'island@example.com','password':'correct-horse'}
                self.assertEqual(request('/api/setup',credentials)[0],200)
                self.assertEqual(request('/api/login',{'name':'island-user','password':'correct-horse'})[0],200)
                self.assertEqual(request('/api/login',{'name':'ISLAND@example.com','password':'correct-horse'})[0],200)
                self.assertEqual(request('/api/login',{'name':'island@example.com','password':'wrong-password'})[0],401)
                duplicate={**credentials,'name':'another-user'}
                self.assertEqual(request('/api/register',duplicate)[0],400)


class BrandingTests(unittest.TestCase):
    def test_github_url_only_accepts_https_repository_urls(self):
        self.assertEqual(clean_github_url(' https://github.com/example/project/ '),
                         'https://github.com/example/project')
        self.assertEqual(clean_github_url('http://github.com/example/project'), '')
        self.assertEqual(clean_github_url('https://example.com/example/project'), '')
        self.assertEqual(clean_github_url('https://github.com.example.com/example/project'), '')

    def test_background_selects_first_supported_image_and_ignores_other_files(self):
        with tempfile.TemporaryDirectory() as directory:
            for name in ('z-image.png','a-image.webp','notes.txt','unsafe.svg'):
                with open(os.path.join(directory,name),'wb') as image:
                    image.write(b'test')
            self.assertEqual(background_image(directory), 'a-image.webp')

    def test_background_is_optional(self):
        with tempfile.TemporaryDirectory() as directory:
            self.assertIsNone(background_image(directory))


class DeploymentSecurityTests(unittest.TestCase):
    def test_registration_is_closed_by_default_and_requires_explicit_opt_in(self):
        with patch.dict(os.environ,{},clear=True):
            self.assertFalse(registration_enabled())
        with patch.dict(os.environ,{'ALLOW_REGISTRATION':'true'},clear=True):
            self.assertTrue(registration_enabled())
        with patch.dict(os.environ,{'ALLOW_REGISTRATION':'invalid'},clear=True):
            self.assertFalse(registration_enabled())

    def test_secure_cookie_flag_is_configurable_and_security_headers_are_present(self):
        with patch.dict(os.environ,{'COOKIE_SECURE':'true'},clear=True):
            self.assertTrue(secure_cookies_enabled())
            self.assertIn('; Secure',session_cookie('token',60))
        with patch.dict(os.environ,{'COOKIE_SECURE':'false'},clear=True):
            self.assertFalse(secure_cookies_enabled())
            self.assertNotIn('; Secure',session_cookie('token',60))
        self.assertEqual(security_headers()['X-Frame-Options'],'DENY')
        self.assertEqual(security_headers()['X-Content-Type-Options'],'nosniff')

    def test_health_endpoint_does_not_require_a_database(self):
        class CaptureHandler(Handler):
            def reply(self,status,body,*args,**kwargs):
                self.response=(status,body)

        request=CaptureHandler.__new__(CaptureHandler)
        request.path='/health'
        request.do_GET()
        self.assertEqual(request.response,(200,{'ok':True}))


if __name__ == '__main__':
    unittest.main()
