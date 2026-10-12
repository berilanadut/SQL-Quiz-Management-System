"""Integration tests use disposable databases, never the user's quiz.db."""
from contextlib import closing
from pathlib import Path
import sqlite3
import tempfile
import unittest
from datetime import datetime
from app import create_app, BASE_DIR, LOCAL_TZ, migrate_response_timestamps, migrate_schedule_timestamps, migrate_attempt_timestamps, date_timestamp, date_text


class QuizUITests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name) / 'quiz.db'
        self.stamp = 1791273600
        with closing(sqlite3.connect(self.path)) as c, c:
            c.executescript((BASE_DIR / 'schema.sql').read_text())
            c.executemany('INSERT INTO users(student_number,first_name,last_name) VALUES(?,?,?)', [('101','Ada','Yılmaz'), ('102','Efe','Kaya')])
            c.executemany("INSERT INTO sessions(title,status) VALUES(?,'not_started')", [('Sınav 1',), ('Sınav 2',)])
            for qid in [1, 2, 3]:
                c.execute('INSERT INTO questions(question_id,question_text) VALUES(?,?)', (qid, f'Soru {qid}'))
                for pos, label in enumerate('ABCD', 1):
                    c.execute('INSERT INTO question_options(option_id,question_id,option_label,option_text,is_correct) VALUES(?,?,?,?,?)',
                              ((qid-1)*4 + pos, qid, label, f'{label} cevabı', int(label == 'A')))
            c.executemany('INSERT INTO session_questions VALUES(?,?,?)', [(1,1,1),(1,2,2),(2,3,1)])
            c.execute('INSERT INTO answers(user_id,session_id,question_id,selected_option_id) VALUES(1,1,1,1)')
        self.original = self.dump_original()
        self.app = create_app({'TESTING': True, 'DATABASE': str(self.path), 'SECRET_KEY': 'test-only-key', 'NOW': lambda: self.stamp})
        self.admin = self.app.test_client()
        self.student = self.app.test_client()
        self.admin.get('/setup')
        self.post(self.admin, '/setup', {'password': 'test-admin-123', 'password_confirm':'test-admin-123'})

    def tearDown(self):
        self.temp.cleanup()

    def dump_original(self):
        with closing(sqlite3.connect(self.path)) as c, c:
            return {table: c.execute(f'SELECT * FROM {table} ORDER BY 1').fetchall() for table in ['users','sessions','questions','question_options','session_questions','answers']}

    def post(self, client, url, data=None, payload=None, follow=False):
        with client.session_transaction() as s:
            csrf = s['csrf']
        if payload is not None:
            return client.post(url, json=payload, headers={'X-CSRF-Token':csrf}, follow_redirects=follow)
        return client.post(url, data=dict(data or {}, csrf=csrf), follow_redirects=follow)

    def date(self, stamp):
        return datetime.fromtimestamp(stamp, LOCAL_TZ).strftime('%Y-%m-%dT%H:%M')

    def schedule(self, opens=None, closes=None, duration=5):
        return self.post(self.admin, '/admin/sessions/1', {'action':'schedule', 'opens_at':self.date(self.stamp-600 if opens is None else opens),
                    'closes_at':self.date(self.stamp+600 if closes is None else closes), 'duration_minutes':str(duration), 'published':'on'}, follow=True)

    def login(self, client=None, number='101'):
        client = client or self.student
        client.get('/login')
        return self.post(client, '/login', {'student_number':number}, follow=True)

    def start(self):
        self.schedule()
        self.login()
        response = self.post(self.student, '/sessions/1/start')
        self.assertEqual(response.status_code, 302)
        self.assertIn('/exam/', response.location)
        return int(response.location.rsplit('/', 1)[1])

    def fetch(self, sql, params=()):
        with closing(sqlite3.connect(self.path)) as c, c:
            return c.execute(sql, params).fetchall()

    def test_migration_and_setup_preserve_sample_data(self):
        self.assertEqual(self.original, self.dump_original())
        self.assertTrue(self.path.with_name('quiz.before_ui.db').exists())
        saved = self.fetch("SELECT value FROM app_settings WHERE key='admin_password'")[0][0]
        self.assertNotEqual(saved, 'test-admin-123')
        self.assertEqual(self.admin.get('/setup').status_code, 302)

    def test_admin_pages_and_student_permissions(self):
        for url in ['/admin','/admin/users','/admin/questions','/admin/sessions/1','/admin/password']:
            self.assertEqual(self.admin.get(url).status_code, 200, url)
        self.login()
        self.assertEqual(self.student.get('/admin').status_code, 302)
        self.assertEqual(self.student.post('/admin/users', data={}).status_code, 400)
        self.assertEqual(self.student.get('/sessions').status_code, 200)

    def test_add_user_question_session_and_assign(self):
        self.post(self.admin, '/admin/users', {'student_number':'103','first_name':'Deniz','last_name':'Yeni'})
        self.assertEqual(len(self.fetch("SELECT * FROM users WHERE student_number='103'")), 1)
        self.post(self.admin, '/admin/users', {'student_number':'103','first_name':'Deniz','last_name':'Yeni'})
        self.assertEqual(len(self.fetch("SELECT * FROM users WHERE student_number='103'")), 1)
        self.post(self.admin, '/admin/questions', {'question_text':'Yeni soru','option_A':'Bir','option_B':'İki','option_C':'Üç','option_D':'Dört','correct':'C'})
        qid = self.fetch("SELECT question_id FROM questions WHERE question_text='Yeni soru'")[0][0]
        self.assertEqual(self.fetch('SELECT SUM(is_correct),COUNT(*) FROM question_options WHERE question_id=?', (qid,))[0], (1,4))
        response = self.post(self.admin, '/admin/sessions/new', {'title':'Yeni sınav'})
        sid = int(response.location.rsplit('/',1)[1])
        self.post(self.admin, f'/admin/sessions/{sid}', {'action':'questions','question_ids':[str(qid),'1']})
        self.assertEqual(self.fetch('SELECT question_id FROM session_questions WHERE session_id=? ORDER BY question_order', (sid,)), [(qid,),(1,)])
        other = self.app.test_client()
        self.assertIn('Deniz', self.login(other, '103').get_data(as_text=True))

    def test_only_available_time_window_allows_start(self):
        self.login()
        self.post(self.student, '/sessions/1/start')
        self.assertFalse(self.fetch('SELECT * FROM quiz_attempts'))
        self.schedule(opens=self.stamp+120,closes=self.stamp+600)
        self.post(self.student, '/sessions/1/start')
        self.assertFalse(self.fetch('SELECT * FROM quiz_attempts'))
        self.schedule(opens=self.stamp-600,closes=self.stamp)
        self.post(self.student, '/sessions/1/start')
        self.assertFalse(self.fetch('SELECT * FROM quiz_attempts'))
        self.schedule(opens=self.stamp,closes=self.stamp+60)
        response = self.post(self.student, '/sessions/1/start')
        self.assertIn('/exam/', response.location)
        self.assertEqual(self.fetch('SELECT deadline FROM quiz_attempts')[0][0], date_text(self.stamp+60))

    def test_invalid_schedule_and_empty_exam_cannot_publish(self):
        response = self.schedule(opens=self.stamp+600,closes=self.stamp)
        self.assertIn('Closing time must be after opening time', response.get_data(as_text=True))
        self.assertFalse(self.fetch('SELECT * FROM quiz_schedule'))
        response = self.schedule(duration=0)
        self.assertFalse(self.fetch('SELECT * FROM quiz_schedule'))
        sid = int(self.post(self.admin,'/admin/sessions/new',{'title':'Boş'}).location.rsplit('/',1)[1])
        response = self.post(self.admin,f'/admin/sessions/{sid}',{'action':'schedule','opens_at':self.date(self.stamp),'closes_at':self.date(self.stamp+600),'duration_minutes':5,'published':'on'}, follow=True)
        self.assertIn('at least one question',response.get_data(as_text=True))

    def test_schedule_text_dates_and_legacy_migration(self):
        self.schedule()
        row = self.fetch('SELECT opens_at, closes_at, typeof(opens_at) FROM quiz_schedule')[0]
        self.assertEqual(row, (datetime.fromtimestamp(self.stamp-600, LOCAL_TZ).strftime('%Y-%m-%d %H:%M:%S'),
                               datetime.fromtimestamp(self.stamp+600, LOCAL_TZ).strftime('%Y-%m-%d %H:%M:%S'), 'text'))
        with closing(sqlite3.connect(self.path)) as c, c:
            c.execute('DROP TABLE quiz_schedule')
            c.executescript((BASE_DIR / 'app_schema.sql').read_text().replace('opens_at TEXT', 'opens_at INTEGER').replace('closes_at TEXT', 'closes_at INTEGER'))
            c.execute('INSERT INTO quiz_schedule VALUES(?,?,?,?,?)', (1, self.stamp-600, self.stamp+600, 5, 1))
            c.commit()
            migrate_schedule_timestamps(c)
            migrate_schedule_timestamps(c)
            self.assertEqual(c.execute('SELECT opens_at,closes_at,typeof(opens_at) FROM quiz_schedule').fetchone(), row)
            self.assertFalse(c.execute('PRAGMA foreign_key_check').fetchall())
        self.login()
        self.assertIn('Open for quizzes', self.student.get('/sessions').get_data(as_text=True))

    def test_legacy_response_time_migration_preserves_answers(self):
        aid = self.start()
        with closing(sqlite3.connect(self.path)) as c, c:
            c.execute('DROP TABLE quiz_responses')
            schema = (BASE_DIR / 'app_schema.sql').read_text().replace('answered_at TEXT NOT NULL', 'answered_at INTEGER NOT NULL')
            c.executescript(schema)
            c.execute('INSERT INTO quiz_responses VALUES(?,?,?,?)', (aid, 1, 1, self.stamp))
            c.execute("CREATE VIEW quiz_responses_readable AS SELECT * FROM quiz_responses")
            c.commit()
            migrate_response_timestamps(c)
            migrate_response_timestamps(c)
            self.assertEqual(c.execute('SELECT * FROM quiz_responses').fetchone(),
                             (aid, 1, 1, datetime.fromtimestamp(self.stamp, LOCAL_TZ).strftime('%Y-%m-%d %H:%M:%S')))
            self.assertFalse(c.execute("SELECT 1 FROM sqlite_master WHERE name='quiz_responses_readable'").fetchall())
            self.assertFalse(c.execute('PRAGMA foreign_key_check').fetchall())
        self.assertEqual(self.original, self.dump_original())

    def test_answers_reload_submit_score_and_no_second_attempt(self):
        aid = self.start()
        self.assertEqual(self.post(self.student,f'/exam/{aid}/answer',payload={'question_id':1,'option_id':1}).status_code, 200)
        self.assertEqual(self.fetch('SELECT answered_at, typeof(answered_at) FROM quiz_responses')[0],
                         (datetime.fromtimestamp(self.stamp, LOCAL_TZ).strftime('%Y-%m-%d %H:%M:%S'), 'text'))
        page = self.student.get(f'/exam/{aid}').get_data(as_text=True)
        self.assertIn('value="1" checked',page)
        self.assertNotIn('correct_option_id',page)
        self.assertNotIn('is_correct',page)
        self.assertEqual(self.post(self.student,f'/exam/{aid}/answer',payload={'question_id':2,'option_id':6}).status_code, 200)
        response = self.post(self.student,f'/exam/{aid}/finish',follow=True)
        self.assertRegex(response.get_data(as_text=True), r'1\s*</strong>\s*<span>\s*Correct')
        self.assertRegex(response.get_data(as_text=True), r'1\s*</strong>\s*<span>\s*Incorrect')
        self.assertEqual(self.post(self.student,f'/exam/{aid}/answer',payload={'question_id':1,'option_id':2}).status_code,409)
        self.assertIn('/result/',self.post(self.student,'/sessions/1/start').location)
        self.assertEqual(len(self.fetch('SELECT * FROM quiz_attempts')),1)
        self.assertEqual(self.original,self.dump_original())

    def test_deadline_survives_reload_and_schedule_changes(self):
        aid = self.start()
        deadline = date_timestamp(self.fetch('SELECT deadline FROM quiz_attempts')[0][0])
        self.stamp += 60
        self.student.get(f'/exam/{aid}')
        self.schedule(duration=10)
        self.assertEqual(self.fetch('SELECT deadline FROM quiz_attempts')[0][0],date_text(deadline))
        self.assertEqual(self.fetch('SELECT started_at FROM quiz_attempts')[0][0],date_text(deadline-300))
        self.stamp = deadline
        response = self.post(self.student,f'/exam/{aid}/answer',payload={'question_id':1,'option_id':1})
        self.assertEqual(response.status_code,409)
        self.assertFalse(self.fetch('SELECT * FROM quiz_responses'))
        result = self.student.get(f'/result/{aid}').get_data(as_text=True)
        self.assertRegex(result, r'2\s*</strong>\s*<span>\s*Blank')

    def test_ownership_and_option_validation(self):
        aid = self.start()
        self.assertEqual(self.post(self.student,f'/exam/{aid}/answer',payload={'question_id':1,'option_id':5}).status_code,400)
        self.assertEqual(self.post(self.student,f'/exam/{aid}/answer',payload={'question_id':3,'option_id':9}).status_code,400)
        other = self.app.test_client()
        self.login(other,'102')
        self.assertEqual(other.get(f'/exam/{aid}').status_code,404)
        self.assertEqual(self.post(other,f'/exam/{aid}/answer',payload={'question_id':1,'option_id':1}).status_code,404)
        self.assertEqual(self.post(other,f'/exam/{aid}/finish').status_code,404)
        self.assertFalse(self.fetch('SELECT * FROM quiz_responses'))

    def test_question_assignment_protects_history_and_started_exams(self):
        response = self.post(self.admin,'/admin/sessions/1',{'action':'questions','question_ids':['2']},follow=True)
        self.assertIn('Questions referenced by sample answers',response.get_data(as_text=True))
        self.assertEqual(self.fetch('SELECT question_id FROM session_questions WHERE session_id=1 ORDER BY question_order'),[(1,),(2,)])
        self.start()
        response = self.post(self.admin,'/admin/sessions/1',{'action':'questions','question_ids':['1','2','3']},follow=True)
        self.assertIn('after students have started',response.get_data(as_text=True))
        self.assertEqual(self.fetch('SELECT COUNT(*) FROM session_questions WHERE session_id=1')[0][0],2)
        self.assertFalse(self.fetch('PRAGMA foreign_key_check'))

    def test_clear_answer_counts_as_blank(self):
        aid = self.start()
        self.post(self.student,f'/exam/{aid}/answer',payload={'question_id':1,'option_id':1})
        self.post(self.student,f'/exam/{aid}/answer',payload={'question_id':1,'option_id':None})
        page = self.post(self.student,f'/exam/{aid}/finish',follow=True).get_data(as_text=True)
        self.assertRegex(page, r'2\s*</strong>\s*<span>\s*Blank')

    def test_password_change_and_logout(self):
        self.post(self.admin,'/admin/password',{'old_password':'test-admin-123','password':'new-admin-456','password_confirm':'new-admin-456'})
        self.post(self.admin,'/logout')
        self.assertEqual(self.admin.get('/admin').status_code,302)
        self.admin.get('/admin/login')
        self.post(self.admin,'/admin/login',{'password':'test-admin-123'})
        self.assertEqual(self.admin.get('/admin').status_code,302)
        self.post(self.admin,'/admin/login',{'password':'new-admin-456'})
        self.assertEqual(self.admin.get('/admin').status_code,200)


if __name__ == '__main__':
    unittest.main(verbosity=2)
