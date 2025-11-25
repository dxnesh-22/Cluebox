import os
import sqlite3
from flask import Flask, request, redirect, url_for, render_template, flash, send_from_directory
from werkzeug.utils import secure_filename
from PIL import Image
import imagehash
from datetime import datetime

# Configuration
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
UPLOAD_FOLDER = os.path.join(BASE_DIR, 'uploads')
DB_PATH = os.path.join(BASE_DIR, 'items.db')
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif'}
IMAGE_HASH_SIZE = 16
MATCH_THRESHOLD = 12  # lower = stricter image similarity

os.makedirs(UPLOAD_FOLDER, exist_ok=True)

app = Flask(__name__)
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['SECRET_KEY'] = 'dev-secret'


# DB helpers
def init_db():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute('''
        CREATE TABLE IF NOT EXISTS items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT,
            location TEXT,
            lost_date TEXT,
            description TEXT,
            status TEXT,
            image_filename TEXT,
            image_hash TEXT,
            created_at TEXT
        )
    ''')
    conn.commit()
    conn.close()


def add_item_to_db(name, location, lost_date, description, status, image_filename, image_hash):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute('''
        INSERT INTO items (name, location, lost_date, description, status, image_filename, image_hash, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    ''', (name, location, lost_date, description, status, image_filename, image_hash, datetime.utcnow().isoformat()))
    conn.commit()
    conn.close()


def query_items_text(q):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    like = f"%{q}%"
    c.execute('''
        SELECT id, name, location, lost_date, description, status, image_filename FROM items
        WHERE name LIKE ? OR location LIKE ? OR description LIKE ? OR lost_date LIKE ?
        ORDER BY created_at DESC
    ''', (like, like, like, like))
    rows = c.fetchall()
    conn.close()
    return rows


def all_items():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute('SELECT id, name, location, lost_date, description, status, image_filename FROM items ORDER BY created_at DESC')
    rows = c.fetchall()
    conn.close()
    return rows


def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS


def compute_hash(image_path):
    try:
        img = Image.open(image_path).convert('RGB')
        ph = imagehash.phash(img, hash_size=IMAGE_HASH_SIZE)
        return ph.__str__()
    except Exception as e:
        print('hash error', e)
        return None


def hamming_distance(hash1, hash2):
    try:
        h1 = imagehash.hex_to_hash(hash1)
        h2 = imagehash.hex_to_hash(hash2)
        return (h1 - h2)
    except Exception:
        return 999


@app.route('/')
def index():
    items = all_items()
    return render_template('index.html', items=items)


@app.route('/add', methods=['GET', 'POST'])
def add_item():
    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        location = request.form.get('location', '').strip()
        lost_date = request.form.get('lost_date', '').strip()
        description = request.form.get('description', '').strip()
        status = request.form.get('status', 'lost')

        file = request.files.get('image')
        filename = None
        img_hash = None
        if file and allowed_file(file.filename):
            filename = secure_filename(f"{int(datetime.utcnow().timestamp())}_{file.filename}")
            save_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
            file.save(save_path)
            img_hash = compute_hash(save_path)
        else:
            flash('Please upload a valid image (png/jpg/jpeg/gif)')
            return redirect(request.url)

        add_item_to_db(name, location, lost_date, description, status, filename, img_hash)
        flash('Item added successfully')
        return redirect(url_for('index'))

    return render_template('add_item.html')


@app.route('/search', methods=['GET', 'POST'])
def search():
    results = []
    if request.method == 'POST':
        text_q = request.form.get('q', '').strip()
        if text_q:
            results = query_items_text(text_q)
            return render_template('results.html', results=results, used='text')

        file = request.files.get('image')
        if file and allowed_file(file.filename):
            tmp_name = secure_filename(f"tmp_{int(datetime.utcnow().timestamp())}_{file.filename}")
            tmp_path = os.path.join(app.config['UPLOAD_FOLDER'], tmp_name)
            file.save(tmp_path)
            query_hash = compute_hash(tmp_path)
            if not query_hash:
                flash('Could not process uploaded image')
                return redirect(request.url)

            conn = sqlite3.connect(DB_PATH)
            c = conn.cursor()
            c.execute('SELECT id, name, location, lost_date, description, status, image_filename, image_hash FROM items')
            rows = c.fetchall()
            conn.close()

            matches = []
            for row in rows:
                db_hash = row[7]
                if not db_hash:
                    continue
                dist = hamming_distance(query_hash, db_hash)
                if dist <= MATCH_THRESHOLD:
                    matches.append((row, dist))

            matches.sort(key=lambda x: x[1])
            results = [m[0][:7] for m in matches]

            try:
                os.remove(tmp_path)
            except OSError:
                pass

            return render_template('results.html', results=results, used='image')

        flash('Please enter a search term or upload an image')
        return redirect(request.url)

    return render_template('search.html')


@app.route('/uploads/<filename>')
def uploaded_file(filename):
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename)


if __name__ == '__main__':
    init_db()
    app.run(debug=True)
