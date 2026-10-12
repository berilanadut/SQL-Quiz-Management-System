"""Local quiz application. Start with: python app.py"""
from contextlib import closing
import hmac
import json
import os
from pathlib import Path
import secrets
import sqlite3
import time
from datetime import datetime
from functools import wraps
from zoneinfo import ZoneInfo

from flask import Flask, abort, flash, g, jsonify, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

BASE_DIR = Path(__file__).resolve().parent
LOCAL_TZ = ZoneInfo('Europe/Istanbul')



def migrate_response_timestamps(connection):
    """Preserve response IDs while converting old Unix times to Istanbul text."""
    columns = connection.execute('PRAGMA table_info(quiz_responses)').fetchall()
    with connection:
        connection.execute('DROP VIEW IF EXISTS quiz_responses_readable')
        if any(row[1] == 'answered_at' and row[2].upper() == 'INTEGER' for row in columns):
            connection.execute('ALTER TABLE quiz_responses RENAME TO quiz_responses_legacy')
            connection.execute("""CREATE TABLE quiz_responses (
                attempt_id INTEGER NOT NULL,
                question_id INTEGER NOT NULL,
                selected_option_id INTEGER,
                answered_at TEXT NOT NULL,
                PRIMARY KEY(attempt_id, question_id),
                FOREIGN KEY(attempt_id, question_id) REFERENCES quiz_attempt_items(attempt_id, question_id),
                FOREIGN KEY(question_id, selected_option_id) REFERENCES question_options(question_id, option_id)
            )""")
            connection.execute("""INSERT INTO quiz_responses
                SELECT attempt_id, question_id, selected_option_id,
                    CASE WHEN typeof(answered_at) IN ('integer', 'real')
                    THEN datetime(answered_at, 'unixepoch', '+3 hours')
                    ELSE answered_at END
                FROM quiz_responses_legacy""")
            connection.execute('DROP TABLE quiz_responses_legacy')



def date_timestamp(value):
    if isinstance(value, str):
        return int(datetime.strptime(value, '%Y-%m-%d %H:%M:%S').replace(tzinfo=LOCAL_TZ).timestamp())
    return value


def date_text(value):
    return datetime.fromtimestamp(date_timestamp(value), LOCAL_TZ).strftime('%Y-%m-%d %H:%M:%S')


def migrate_schedule_timestamps(connection):
    """Convert existing schedule dates without changing their actual times."""
    columns = connection.execute('PRAGMA table_info(quiz_schedule)').fetchall()
    if not any(row[1] == 'opens_at' and row[2].upper() == 'INTEGER' for row in columns):
        return
    with connection:
        connection.execute('ALTER TABLE quiz_schedule RENAME TO quiz_schedule_legacy')
        connection.execute("""CREATE TABLE quiz_schedule (
            session_id INTEGER PRIMARY KEY REFERENCES sessions(session_id),
            opens_at TEXT NOT NULL,
            closes_at TEXT NOT NULL CHECK(closes_at > opens_at),
            duration_minutes INTEGER NOT NULL CHECK(duration_minutes BETWEEN 1 AND 600),
            published INTEGER NOT NULL DEFAULT 0 CHECK(published IN (0,1))
        )""")
        rows = connection.execute('SELECT * FROM quiz_schedule_legacy').fetchall()
        connection.executemany('INSERT INTO quiz_schedule VALUES(?,?,?,?,?)',
            [(row[0], date_text(row[1]), date_text(row[2]), row[3], row[4]) for row in rows])
        connection.execute('DROP TABLE quiz_schedule_legacy')



def migrate_attempt_timestamps(connection):
    """Rebuild the parent table atomically, preserving child foreign keys."""
    columns = connection.execute('PRAGMA table_info(quiz_attempts)').fetchall()
    if not any(row[1] == 'started_at' and row[2].upper() == 'INTEGER' for row in columns):
        return
    connection.commit()
    foreign_keys = connection.execute('PRAGMA foreign_keys').fetchone()[0]
    connection.execute('PRAGMA foreign_keys=OFF')
    try:
        connection.execute('BEGIN IMMEDIATE')
        connection.execute("""CREATE TABLE quiz_attempts_new (
            attempt_id INTEGER PRIMARY KEY,
            user_id INTEGER NOT NULL REFERENCES users(user_id),
            session_id INTEGER NOT NULL REFERENCES sessions(session_id),
            started_at TEXT NOT NULL,
            deadline TEXT NOT NULL CHECK(deadline > started_at),
            submitted_at TEXT,
            UNIQUE(user_id, session_id)
        )""")
        rows = connection.execute('SELECT * FROM quiz_attempts').fetchall()
        connection.executemany('INSERT INTO quiz_attempts_new VALUES(?,?,?,?,?,?)',
            [(r[0], r[1], r[2], date_text(r[3]), date_text(r[4]),
              date_text(r[5]) if r[5] is not None else None) for r in rows])
        connection.execute('DROP TABLE quiz_attempts')
        connection.execute('ALTER TABLE quiz_attempts_new RENAME TO quiz_attempts')
        connection.execute('CREATE INDEX idx_quiz_attempt_session ON quiz_attempts(session_id, submitted_at)')
        if connection.execute('PRAGMA foreign_key_check').fetchall():
            raise RuntimeError('Attempt timestamp migration failed its relationship check.')
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.execute(f'PRAGMA foreign_keys={foreign_keys}')


def create_app(test_config=None):
    app = Flask(__name__)
    app.config.update(DATABASE=str(BASE_DIR / 'quiz.db'), MAX_CONTENT_LENGTH=1024 * 1024,
                      SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE='Lax',
                      NOW=lambda: int(time.time()))
    if test_config:
        app.config.update(test_config)
    if not app.config.get('SECRET_KEY'):
        secret_path = BASE_DIR / '.quiz-secret'
        if not secret_path.exists():
            try:
                with secret_path.open('x') as f:
                    f.write(secrets.token_hex(32))
                secret_path.chmod(0o600)
            except FileExistsError:
                pass
        app.config['SECRET_KEY'] = secret_path.read_text().strip()

    def now():
        return app.config['NOW']()

    def db():
        if 'db' not in g:
            g.db = sqlite3.connect(app.config['DATABASE'], timeout=10)
            g.db.row_factory = sqlite3.Row
            g.db.execute('PRAGMA foreign_keys=ON')
        return g.db

    @app.teardown_appcontext
    def close_db(error):
        if 'db' in g:
            g.pop('db').close()

    def initialize():
        path = Path(app.config['DATABASE'])
        if not path.exists():
            raise RuntimeError('quiz.db was not found. Run python seed.py first.')
        connection = db()
        if not connection.execute("SELECT 1 FROM sqlite_master WHERE name='app_settings'").fetchone():
            backup_path = path.with_name(path.stem + '.before_ui.db')
            if not backup_path.exists():
                with closing(sqlite3.connect(backup_path)) as backup:
                    connection.backup(backup)
        connection.executescript((BASE_DIR / 'app_schema.sql').read_text())
        connection.commit()
        migrate_response_timestamps(connection)
        migrate_schedule_timestamps(connection)
        migrate_attempt_timestamps(connection)

    def configured():
        return db().execute("SELECT value FROM app_settings WHERE key='admin_password'").fetchone()

    def expire_attempts():
        db().execute('UPDATE quiz_attempts SET submitted_at=deadline WHERE submitted_at IS NULL AND deadline<=?', (date_text(now()),))
        db().commit()

    @app.before_request
    def prepare_request():
        session.setdefault('csrf', secrets.token_hex(24))
        if request.method == 'POST':
            token = request.headers.get('X-CSRF-Token') or request.form.get('csrf', '')
            if not hmac.compare_digest(session['csrf'], token):
                abort(400, 'Your session could not be verified. Refresh the page and try again.')
        g.user = None
        if session.get('user_id'):
            g.user = db().execute('SELECT * FROM users WHERE user_id=?', (session['user_id'],)).fetchone()
            if g.user is None:
                session.pop('user_id', None)
        if request.endpoint != 'static':
            expire_attempts()

    @app.context_processor
    def context():
        return {'csrf': session.get('csrf'), 'admin': session.get('admin', False), 'current_user': g.get('user')}

    @app.template_filter('localdate')
    def localdate(value):
        return datetime.fromtimestamp(date_timestamp(value), LOCAL_TZ).strftime('%d.%m.%Y · %H:%M') if value else '—'

    @app.template_filter('dateinput')
    def dateinput(value):
        return datetime.fromtimestamp(date_timestamp(value), LOCAL_TZ).strftime('%Y-%m-%dT%H:%M') if value else ''

    def student_required(fn):
        @wraps(fn)
        def wrapped(*args, **kwargs):
            if not g.user:
                return redirect(url_for('login'))
            return fn(*args, **kwargs)
        return wrapped

    def admin_required(fn):
        @wraps(fn)
        def wrapped(*args, **kwargs):
            if not session.get('admin'):
                return redirect(url_for('admin_login'))
            return fn(*args, **kwargs)
        return wrapped

    def rotate_session(**values):
        session.clear()
        session.update(values)
        session['csrf'] = secrets.token_hex(24)

    @app.route('/')
    def index():
        return redirect(url_for('admin_dashboard' if session.get('admin') else 'student_dashboard' if g.user else 'login'))

    @app.route('/login', methods=['GET', 'POST'])
    def login():
        if request.method == 'POST':
            user = db().execute('SELECT * FROM users WHERE student_number=?', (request.form.get('student_number', '').strip(),)).fetchone()
            if user:
                rotate_session(user_id=user['user_id'])
                return redirect(url_for('student_dashboard'))
            flash('This student number was not found. Contact your administrator.', 'error')
        return render_template('login.html', mode='student')

    @app.route('/admin/login', methods=['GET', 'POST'])
    def admin_login():
        if not configured():
            return redirect(url_for('setup'))
        if request.method == 'POST':
            if check_password_hash(configured()['value'], request.form.get('password', '')):
                rotate_session(admin=True)
                return redirect(url_for('admin_dashboard'))
            flash('Incorrect administrator password.', 'error')
        return render_template('login.html', mode='admin')

    @app.route('/setup', methods=['GET', 'POST'])
    def setup():
        if configured():
            return redirect(url_for('admin_login'))
        if not app.testing and request.remote_addr not in ('127.0.0.1', '::1'):
            abort(403, 'Initial administrator setup must be completed on this computer.')
        if request.method == 'POST':
            password = request.form.get('password', '')
            if len(password) < 8 or password != request.form.get('password_confirm'):
                flash('Use at least 8 characters and make sure both passwords match.', 'error')
            else:
                with db():
                    db().execute('INSERT OR IGNORE INTO app_settings(key,value) VALUES(?,?)',
                                 ('admin_password', generate_password_hash(password)))
                # The first successful setup owns the account, even during concurrent requests.
                if check_password_hash(configured()['value'], password):
                    rotate_session(admin=True)
                    flash('Your administrator account is ready. You can now set session dates and durations.', 'success')
                    return redirect(url_for('admin_dashboard'))
                return redirect(url_for('admin_login'))
        return render_template('login.html', mode='setup')

    @app.post('/logout')
    def logout():
        session.clear()
        return redirect(url_for('login'))

    def sessions_list(user_id=None):
        rows = db().execute('''SELECT s.*, p.opens_at,p.closes_at,p.duration_minutes,p.published,
                 (SELECT COUNT(*) FROM session_questions sq WHERE sq.session_id=s.session_id) question_count
                 FROM sessions s LEFT JOIN quiz_schedule p USING(session_id) ORDER BY s.session_id''').fetchall()
        items = []
        for row in rows:
            item = dict(row)
            if not row['published']:
                item['availability'], item['label'] = 'draft', 'Not scheduled'
            elif now() < date_timestamp(row['opens_at']):
                item['availability'], item['label'] = 'upcoming', 'Upcoming'
            elif now() >= date_timestamp(row['closes_at']):
                item['availability'], item['label'] = 'closed', 'Closed'
            else:
                item['availability'], item['label'] = 'open', 'Open for quizzes'
            item['attempt'] = db().execute('SELECT * FROM quiz_attempts WHERE session_id=? AND user_id=?', (row['session_id'], user_id)).fetchone() if user_id else None
            items.append(item)
        return items

    @app.get('/sessions')
    @student_required
    def student_dashboard():
        return render_template('sessions.html', quizzes=sessions_list(g.user['user_id']))

    def owned_attempt(attempt_id):
        attempt = db().execute('SELECT a.*,s.title FROM quiz_attempts a JOIN sessions s USING(session_id) WHERE attempt_id=? AND user_id=?', (attempt_id, g.user['user_id'])).fetchone()
        if not attempt:
            abort(404)
        return attempt

    @app.post('/sessions/<int:session_id>/start')
    @student_required
    def start_exam(session_id):
        c = db()
        c.execute('BEGIN IMMEDIATE')
        try:
            old = c.execute('SELECT * FROM quiz_attempts WHERE user_id=? AND session_id=?', (g.user['user_id'], session_id)).fetchone()
            if old:
                c.rollback()
                return redirect(url_for('exam' if old['submitted_at'] is None else 'result', attempt_id=old['attempt_id']))
            schedule = c.execute('SELECT * FROM quiz_schedule WHERE session_id=?', (session_id,)).fetchone()
            started = now()
            if not schedule or not schedule['published'] or not (date_timestamp(schedule['opens_at']) <= started < date_timestamp(schedule['closes_at'])):
                c.rollback()
                flash('This session is not currently open for quizzes.', 'error')
                return redirect(url_for('student_dashboard'))
            questions = c.execute('SELECT q.*,sq.question_order FROM session_questions sq JOIN questions q USING(question_id) WHERE session_id=? ORDER BY question_order', (session_id,)).fetchall()
            if not questions:
                raise ValueError('This session has no questions yet.')
            items = []
            for q in questions:
                options = [dict(o) for o in c.execute('SELECT option_id,option_label,option_text,is_correct FROM question_options WHERE question_id=? ORDER BY option_label', (q['question_id'],))]
                correct = [o['option_id'] for o in options if o['is_correct']]
                if len(options) != 4 or len(correct) != 1:
                    raise ValueError('The session questions are not ready. Contact your administrator.')
                items.append((q, options, correct[0]))
            deadline = min(started + schedule['duration_minutes'] * 60, date_timestamp(schedule['closes_at']))
            attempt_id = c.execute('INSERT INTO quiz_attempts(user_id,session_id,started_at,deadline) VALUES(?,?,?,?)', (g.user['user_id'], session_id, date_text(started), date_text(deadline))).lastrowid
            for q, options, correct in items:
                safe_options = [{k: v for k, v in o.items() if k != 'is_correct'} for o in options]
                c.execute('INSERT INTO quiz_attempt_items VALUES(?,?,?,?,?,?)', (attempt_id, q['question_id'], q['question_order'], q['question_text'], json.dumps(safe_options, ensure_ascii=False), correct))
            c.commit()
            return redirect(url_for('exam', attempt_id=attempt_id))
        except ValueError as error:
            c.rollback()
            flash(str(error), 'error')
            return redirect(url_for('student_dashboard'))
        except Exception:
            c.rollback()
            raise

    @app.get('/exam/<int:attempt_id>')
    @student_required
    def exam(attempt_id):
        attempt = owned_attempt(attempt_id)
        if attempt['submitted_at'] is not None:
            return redirect(url_for('result', attempt_id=attempt_id))
        items = []
        for row in db().execute('''SELECT i.*,r.selected_option_id FROM quiz_attempt_items i LEFT JOIN quiz_responses r USING(attempt_id,question_id) WHERE i.attempt_id=? ORDER BY i.position''', (attempt_id,)):
            item = {'question_id': row['question_id'], 'question_text': row['question_text'], 'position': row['position'],
                    'options': json.loads(row['options_json']), 'selected_option_id': row['selected_option_id']}
            items.append(item)
        return render_template('exam.html', attempt=attempt, items=items, server_now=now(), deadline_timestamp=date_timestamp(attempt['deadline']))

    @app.post('/exam/<int:attempt_id>/answer')
    @student_required
    def save_answer(attempt_id):
        c = db()
        c.execute('BEGIN IMMEDIATE')
        try:
            attempt = owned_attempt(attempt_id)
            stamp = now()
            if attempt['submitted_at'] is not None or stamp >= date_timestamp(attempt['deadline']):
                c.execute('UPDATE quiz_attempts SET submitted_at=deadline WHERE attempt_id=? AND submitted_at IS NULL', (attempt_id,))
                c.commit()
                return jsonify(error='Your quiz time has expired.', redirect=url_for('result', attempt_id=attempt_id)), 409
            data = request.get_json(silent=True) or {}
            question_id = data.get('question_id')
            option_id = data.get('option_id')
            if type(question_id) is not int or (option_id is not None and type(option_id) is not int):
                abort(400)
            item = c.execute('SELECT * FROM quiz_attempt_items WHERE attempt_id=? AND question_id=?', (attempt_id, question_id)).fetchone()
            if not item or (option_id is not None and option_id not in [o['option_id'] for o in json.loads(item['options_json'])]):
                abort(400, 'Invalid question or option.')
            c.execute('''INSERT INTO quiz_responses VALUES(?,?,?,?) ON CONFLICT(attempt_id,question_id)
                         DO UPDATE SET selected_option_id=excluded.selected_option_id,answered_at=excluded.answered_at''',
                      (attempt_id, question_id, option_id, datetime.fromtimestamp(stamp, LOCAL_TZ).strftime("%Y-%m-%d %H:%M:%S")))
            c.commit()
            return jsonify(saved=True)
        except Exception:
            c.rollback()
            raise

    @app.post('/exam/<int:attempt_id>/finish')
    @student_required
    def finish_exam(attempt_id):
        c = db()
        c.execute('BEGIN IMMEDIATE')
        attempt = owned_attempt(attempt_id)
        c.execute('UPDATE quiz_attempts SET submitted_at=? WHERE attempt_id=? AND submitted_at IS NULL', (date_text(min(now(), date_timestamp(attempt['deadline']))), attempt_id))
        c.commit()
        return redirect(url_for('result', attempt_id=attempt_id))

    def score(attempt_id):
        return db().execute('''SELECT COUNT(*) total,
                  COALESCE(SUM(r.selected_option_id=i.correct_option_id),0) correct,
                  COALESCE(SUM(r.selected_option_id IS NOT NULL AND r.selected_option_id<>i.correct_option_id),0) wrong,
                  COALESCE(SUM(r.selected_option_id IS NULL),0) blank
                  FROM quiz_attempt_items i LEFT JOIN quiz_responses r USING(attempt_id,question_id) WHERE i.attempt_id=?''', (attempt_id,)).fetchone()

    @app.get('/result/<int:attempt_id>')
    @student_required
    def result(attempt_id):
        attempt = owned_attempt(attempt_id)
        if attempt['submitted_at'] is None:
            return redirect(url_for('exam', attempt_id=attempt_id))
        return render_template('result.html', attempt=attempt, score=score(attempt_id))

    @app.get('/admin')
    @admin_required
    def admin_dashboard():
        counts = {t: db().execute(f'SELECT COUNT(*) FROM {t}').fetchone()[0] for t in ['users', 'questions', 'sessions', 'quiz_attempts']}
        attempts = db().execute('''SELECT a.*,s.title,u.student_number,u.first_name,u.last_name,
                    (SELECT COUNT(*) FROM quiz_responses r WHERE r.attempt_id=a.attempt_id AND selected_option_id IS NOT NULL) answered,
                    (SELECT COUNT(*) FROM quiz_attempt_items i WHERE i.attempt_id=a.attempt_id) total
                    FROM quiz_attempts a JOIN users u USING(user_id) JOIN sessions s USING(session_id) ORDER BY started_at DESC''').fetchall()
        results = [dict(a, score=dict(score(a['attempt_id'])) if a['submitted_at'] is not None else None) for a in attempts]
        return render_template('admin.html', counts=counts, quizzes=sessions_list(), attempts=results)

    @app.route('/admin/users', methods=['GET', 'POST'])
    @admin_required
    def admin_users():
        if request.method == 'POST':
            values = [request.form.get(k, '').strip() for k in ['student_number', 'first_name', 'last_name']]
            if not all(values) or any(len(v) > 100 for v in values):
                flash('Enter a student number, first name, and last name (up to 100 characters each).', 'error')
            else:
                try:
                    with db():
                        db().execute('INSERT INTO users(student_number,first_name,last_name) VALUES(?,?,?)', values)
                    flash('User added. They can now sign in with their student number.', 'success')
                    return redirect(url_for('admin_users'))
                except sqlite3.IntegrityError:
                    flash('This student number is already registered.', 'error')
        search = request.args.get('q', '').strip()
        users = db().execute('SELECT * FROM users WHERE student_number LIKE ? OR first_name LIKE ? OR last_name LIKE ? ORDER BY user_id', tuple(['%' + search + '%'] * 3)).fetchall()
        return render_template('users.html', users=users, search=search)

    @app.route('/admin/questions', methods=['GET', 'POST'])
    @admin_required
    def admin_questions():
        if request.method == 'POST':
            text = request.form.get('question_text', '').strip()
            options = [request.form.get('option_' + label, '').strip() for label in 'ABCD']
            correct = request.form.get('correct', '')
            if not text or len(text) > 4000 or not all(options) or any(len(o) > 1000 for o in options) or correct not in list('ABCD'):
                flash('Enter the question text, all four options, and the correct answer.', 'error')
            else:
                with db():
                    question_id = db().execute('INSERT INTO questions(question_text) VALUES(?)', (text,)).lastrowid
                    for label, option in zip('ABCD', options):
                        db().execute('INSERT INTO question_options(question_id,option_label,option_text,is_correct) VALUES(?,?,?,?)', (question_id, label, option, int(label == correct)))
                flash('Added to the question bank. Assign it to a quiz from the session page.', 'success')
                return redirect(url_for('admin_questions'))
        search = request.args.get('q', '').strip()
        questions = []
        for q in db().execute('SELECT * FROM questions WHERE question_text LIKE ? ORDER BY question_id', ('%' + search + '%',)):
            questions.append(dict(q, options=db().execute('SELECT * FROM question_options WHERE question_id=? ORDER BY option_label', (q['question_id'],)).fetchall(),
                                  sessions=db().execute('SELECT s.title FROM sessions s JOIN session_questions sq USING(session_id) WHERE sq.question_id=?', (q['question_id'],)).fetchall()))
        return render_template('questions.html', questions=questions, search=search)

    @app.post('/admin/sessions/new')
    @admin_required
    def new_session():
        title = request.form.get('title', '').strip()
        if not title or len(title) > 200:
            flash('Enter a session title (up to 200 characters).', 'error')
            return redirect(url_for('admin_dashboard'))
        try:
            with db():
                sid = db().execute("INSERT INTO sessions(title,status) VALUES(?,'not_started')", (title,)).lastrowid
            return redirect(url_for('admin_session', session_id=sid))
        except sqlite3.IntegrityError:
            flash('A session with this title already exists.', 'error')
            return redirect(url_for('admin_dashboard'))

    def parse_date(value):
        dt = datetime.strptime(value, '%Y-%m-%dT%H:%M').replace(tzinfo=LOCAL_TZ)
        return int(dt.timestamp())

    @app.route('/admin/sessions/<int:session_id>', methods=['GET', 'POST'])
    @admin_required
    def admin_session(session_id):
        quiz = db().execute('SELECT * FROM sessions WHERE session_id=?', (session_id,)).fetchone()
        if not quiz:
            abort(404)
        if request.method == 'POST':
            action = request.form.get('action')
            try:
                c = db()
                c.execute('BEGIN IMMEDIATE')
                if action == 'schedule':
                    opens = parse_date(request.form.get('opens_at', ''))
                    closes = parse_date(request.form.get('closes_at', ''))
                    duration = int(request.form.get('duration_minutes', '0'))
                    published = int(request.form.get('published') == 'on')
                    if closes <= opens or not 1 <= duration <= 600:
                        raise ValueError('Closing time must be after opening time, and duration must be between 1 and 600 minutes.')
                    if published and not c.execute('SELECT 1 FROM session_questions WHERE session_id=?', (session_id,)).fetchone():
                        raise ValueError('Add at least one question before publishing this session.')
                    c.execute('''INSERT INTO quiz_schedule VALUES(?,?,?,?,?) ON CONFLICT(session_id) DO UPDATE SET
                                 opens_at=excluded.opens_at,closes_at=excluded.closes_at,duration_minutes=excluded.duration_minutes,published=excluded.published''', (session_id, date_text(opens), date_text(closes), duration, published))
                    message = 'Dates, duration, and publishing settings saved.'
                elif action == 'questions':
                    if c.execute('SELECT 1 FROM quiz_attempts WHERE session_id=?', (session_id,)).fetchone():
                        raise ValueError('The question list cannot change after students have started the quiz.')
                    ids = [int(x) for x in request.form.getlist('question_ids')]
                    if len(set(ids)) != len(ids):
                        raise ValueError('The same question cannot be added twice.')
                    # Removing an old question must not orphan the existing historical answers.
                    old_answered = {r[0] for r in c.execute('SELECT DISTINCT question_id FROM answers WHERE session_id=?', (session_id,))}
                    if not old_answered.issubset(ids):
                        raise ValueError('Questions referenced by sample answers cannot be removed. You can create a new session.')
                    if c.execute('SELECT 1 FROM quiz_schedule WHERE session_id=? AND published=1', (session_id,)).fetchone() and not ids:
                        raise ValueError('A published session must have at least one question.')
                    if ids:
                        marks = ','.join('?' for _ in ids)
                        valid = c.execute(f'''SELECT q.question_id FROM questions q LEFT JOIN question_options o USING(question_id)
                                              WHERE q.question_id IN ({marks}) GROUP BY q.question_id HAVING COUNT(o.option_id)=4 AND SUM(o.is_correct)=1''', ids).fetchall()
                        if len(valid) != len(ids):
                            raise ValueError('A selected question has invalid or missing options.')
                    # Temporary positive orders avoid colliding with UNIQUE while reordering.
                    offset = c.execute('SELECT COALESCE(MAX(question_order),0) FROM session_questions WHERE session_id=?', (session_id,)).fetchone()[0] + len(ids) + 1
                    c.execute('UPDATE session_questions SET question_order=question_order+? WHERE session_id=?', (offset, session_id))
                    for row in c.execute('SELECT question_id FROM session_questions WHERE session_id=?', (session_id,)).fetchall():
                        if row[0] not in ids:
                            c.execute('DELETE FROM session_questions WHERE session_id=? AND question_id=?', (session_id, row[0]))
                    for position, qid in enumerate(ids, 1):
                        c.execute('''INSERT INTO session_questions VALUES(?,?,?) ON CONFLICT(session_id,question_id)
                                     DO UPDATE SET question_order=excluded.question_order''', (session_id, qid, position))
                    message = 'Session questions saved.'
                else:
                    raise ValueError('Invalid action.')
                c.commit()
                flash(message, 'success')
                return redirect(url_for('admin_session', session_id=session_id))
            except (ValueError, sqlite3.IntegrityError) as error:
                db().rollback()
                flash(str(error) if isinstance(error, ValueError) else 'This action could not be completed because of record relationships.', 'error')
        schedule = db().execute('SELECT * FROM quiz_schedule WHERE session_id=?', (session_id,)).fetchone()
        assigned = [r[0] for r in db().execute('SELECT question_id FROM session_questions WHERE session_id=? ORDER BY question_order', (session_id,))]
        protected = [r[0] for r in db().execute('SELECT DISTINCT question_id FROM answers WHERE session_id=?', (session_id,))]
        locked = bool(db().execute('SELECT 1 FROM quiz_attempts WHERE session_id=?', (session_id,)).fetchone())
        questions = db().execute('SELECT * FROM questions ORDER BY question_id').fetchall()
        return render_template('schedule.html', quiz=quiz, schedule=schedule, assigned=assigned, protected=protected, locked=locked, questions=questions)

    @app.route('/admin/password', methods=['GET', 'POST'])
    @admin_required
    def password():
        if request.method == 'POST':
            new = request.form.get('password', '')
            if not check_password_hash(configured()['value'], request.form.get('old_password', '')):
                flash('The current password is incorrect.', 'error')
            elif len(new) < 8 or new != request.form.get('password_confirm'):
                flash('New passwords must match and contain at least 8 characters.', 'error')
            else:
                with db():
                    db().execute("UPDATE app_settings SET value=? WHERE key='admin_password'", (generate_password_hash(new),))
                flash('Administrator password changed.', 'success')
                return redirect(url_for('admin_dashboard'))
        return render_template('password.html')

    @app.errorhandler(400)
    @app.errorhandler(403)
    @app.errorhandler(404)
    @app.errorhandler(413)
    def error_page(error):
        if request.is_json:
            return jsonify(error=str(error.description)), error.code
        return render_template('error.html', error=error), error.code

    with app.app_context():
        initialize()
    return app


if __name__ == '__main__':
    create_app().run(host='127.0.0.1', port=int(os.environ.get('PORT', 5050)), debug=False)
