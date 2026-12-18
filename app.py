import os
import sqlite3
import uuid

from flask import Flask, redirect, render_template, request, send_from_directory, url_for
from werkzeug.utils import secure_filename


BASE_DIR = os.path.abspath(os.path.dirname(__file__))
DATABASE = os.getenv('DATABASE_PATH', os.path.join(BASE_DIR, 'my_db.db'))
UPLOAD_FOLDER = os.getenv('UPLOAD_FOLDER', os.path.join(BASE_DIR, 'static', 'uploads'))
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'webp'}

app = Flask(__name__)
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

os.makedirs(os.path.dirname(DATABASE) or BASE_DIR, exist_ok=True)
os.makedirs(UPLOAD_FOLDER, exist_ok=True)


def connect_db():
    return sqlite3.connect(DATABASE)


def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS


with connect_db() as db:
    db.execute('''
    CREATE TABLE IF NOT EXISTS products (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        price INTEGER NOT NULL,
        desc TEXT NOT NULL,
        image TEXT NOT NULL,
        likes INTEGER NOT NULL DEFAULT 0
    )
    ''')
    try:
        db.execute('ALTER TABLE products ADD COLUMN likes INTEGER NOT NULL DEFAULT 0')
    except sqlite3.OperationalError:
        pass
    db.execute('''
    CREATE TABLE IF NOT EXISTS comments (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        product_id INTEGER NOT NULL,
        text TEXT NOT NULL,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (product_id) REFERENCES products(id)
    )
    ''')


@app.route('/uploads/<path:filename>')
def uploaded_file(filename):
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename)


@app.route('/')
def index():
    with connect_db() as db:
        db.row_factory = sqlite3.Row
        products = db.execute(
            '''SELECT p.*,
                      (SELECT COUNT(*) FROM comments c WHERE c.product_id = p.id) AS comment_count
               FROM products p
               ORDER BY p.id DESC'''
        ).fetchall()

        comments = {}
        for product in products:
            comments[product['id']] = db.execute(
                'SELECT text, created_at FROM comments WHERE product_id = ? ORDER BY id DESC',
                (product['id'],)
            ).fetchall()

    return render_template('index.html', products=products, comments=comments)


@app.route('/like/<int:product_id>', methods=['POST'])
def like_product(product_id):
    with connect_db() as db:
        db.execute(
            'UPDATE products SET likes = likes + 1 WHERE id = ?',
            (product_id,)
        )
    return redirect(url_for('index'))


@app.route('/comment/<int:product_id>', methods=['POST'])
def add_comment(product_id):
    text = request.form.get('comment', '').strip()
    if text:
        with connect_db() as db:
            db.execute(
                'INSERT INTO comments (product_id, text) VALUES (?, ?)',
                (product_id, text)
            )
    return redirect(url_for('index'))


@app.route('/add', methods=['GET', 'POST'])
def add_product():
    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        price = request.form.get('price', '').strip()
        desc = request.form.get('desc', '').strip()
        image = request.files.get('image')

        if not name or not price or not desc or not image or not image.filename:
            return redirect(url_for('add_product'))

        if not allowed_file(image.filename):
            return redirect(url_for('add_product'))

        try:
            price_value = int(price)
        except ValueError:
            return redirect(url_for('add_product'))

        extension = secure_filename(image.filename).rsplit('.', 1)[1].lower()
        filename = f'{uuid.uuid4().hex}.{extension}'
        image.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))

        with connect_db() as db:
            db.execute(
                'INSERT INTO products (name, price, desc, image) VALUES (?, ?, ?, ?)',
                (name, price_value, desc, filename)
            )

        return redirect(url_for('index'))

    return render_template('add.html')


if __name__ == '__main__':
    port = int(os.getenv('PORT', '5000'))
    app.run(host='0.0.0.0', port=port)
