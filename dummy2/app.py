from flask import Flask, render_template, request, redirect, url_for, session, g, jsonify
import sqlite3
from werkzeug.security import generate_password_hash, check_password_hash
import os

app = Flask(__name__)
app.secret_key = os.environ.get('SECRET_KEY', 'dev-secret-please-change')
DATABASE = 'database.db'
# ---------------- Database connection ----------------

def get_db():
    conn = sqlite3.connect("database.db")
    conn.row_factory = sqlite3.Row
    return conn

#---------------- search route ----------------
@app.route('/search')
def search():
    query = request.args.get('q', '').strip()

    conn = sqlite3.connect("database.db")
    conn.row_factory = sqlite3.Row
    c = conn.cursor()

    # Search in restaurants
    c.execute("""
        SELECT * FROM restaurants 
        WHERE name LIKE ? OR cuisine LIKE ?
    """, ('%' + query + '%', '%' + query + '%'))
    restaurant_results = c.fetchall()

    # Search in menu items
    c.execute("""
        SELECT menu_items.*, restaurants.name AS restaurant_name
        FROM menu_items
        JOIN restaurants ON restaurants.id = menu_items.restaurant_id
        WHERE menu_items.name LIKE ?
    """, ('%' + query + '%',))
    menu_results = c.fetchall()

    conn.close()

    return render_template(
        "search.html",
        query=query,
        restaurant_results=restaurant_results,
        menu_results=menu_results
    )

# ---------------- DB helpers ----------------
def get_db():
    db = getattr(g, '_database', None)
    if db is None:
        db = g._database = sqlite3.connect(DATABASE)
        db.row_factory = sqlite3.Row
    return db

@app.teardown_appcontext
def close_connection(exception):
    db = getattr(g, '_database', None)
    if db is not None:
        db.close()

# ---------------- Utility ----------------
def query_db(query, args=(), one=False):
    cur = get_db().execute(query, args)
    rv = cur.fetchall()
    cur.close()
    return (rv[0] if rv else None) if one else rv

def execute_db(query, args=()):
    cur = get_db().execute(query, args)
    get_db().commit()
    return cur.lastrowid

# ---------------- Auth routes ----------------
@app.route('/signup', methods=['GET','POST'])
def signup():
    if request.method == 'POST':
        name = request.form['name'].strip()
        email = request.form['email'].strip().lower()
        password = request.form['password']
        if not name or not email or not password:
            return "All fields required", 400
        hashed = generate_password_hash(password)
        try:
            execute_db('INSERT INTO users (name,email,password) VALUES (?,?,?)', (name,email,hashed))
        except sqlite3.IntegrityError:
            return "Email already registered", 400
        return redirect(url_for('login'))
    return render_template('signup.html')

@app.route('/login', methods=['GET','POST'])
def login():
    if request.method == 'POST':
        email = request.form['email'].strip().lower()
        password = request.form['password']
        user = query_db('SELECT * FROM users WHERE email=?', (email,), one=True)
        if user and check_password_hash(user['password'], password):
            session['user_id'] = user['id']
            session['user_name'] = user['name']
            # initialize empty cart if not present
            session.setdefault('cart', {})
            return redirect(url_for('index'))
        return "Incorrect email or password", 401
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('index'))

# ---------------- Index & Restaurants ----------------
@app.route('/')
def index():
    restaurants = query_db('SELECT * FROM restaurants')
    return render_template('index.html', restaurants=restaurants)

@app.route('/restaurant/<int:rid>')
def restaurant(rid):
    r = query_db('SELECT * FROM restaurants WHERE id=?', (rid,), one=True)
    if not r:
        return "Restaurant not found", 404
    menu = query_db('SELECT * FROM menu_items WHERE restaurant_id=?', (rid,))
    return render_template('restaurant.html', res=r, menu=menu)

# ---------------- Favorites (server side) ----------------
@app.route('/favorite/<int:rid>', methods=['POST'])
def add_favorite(rid):
    if 'user_id' not in session:
        return jsonify({'error':'login_required'}), 401
    uid = session['user_id']
    existing = query_db('SELECT * FROM favorites WHERE user_id=? AND restaurant_id=?', (uid,rid), one=True)
    if existing:
        return jsonify({'message':'already_favorite'})
    execute_db('INSERT INTO favorites (user_id, restaurant_id) VALUES (?,?)', (uid,rid))
    return jsonify({'message':'added'})

@app.route('/favorites')
def favorites():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    uid = session['user_id']
    favs = query_db('SELECT restaurants.* FROM restaurants JOIN favorites ON restaurants.id=favorites.restaurant_id WHERE favorites.user_id=?', (uid,))
    return render_template('favorites.html', restaurants=favs)

# ---------------- Cart (session-based) ----------------
# cart stored in session as {menu_item_id: quantity}
@app.route('/cart')
def view_cart():
    cart = session.get('cart', {})
    items = []
    total = 0
    if cart:
        ids = ','.join(map(str, cart.keys()))
        placeholders = ','.join('?' for _ in cart.keys())
        rows = query_db(f'SELECT * FROM menu_items WHERE id IN ({placeholders})', tuple(cart.keys()))
        for r in rows:
            qty = cart[str(r['id'])]
            subtotal = qty * r['price']
            total += subtotal
            items.append({'id': r['id'], 'name': r['name'], 'price': r['price'], 'qty': qty, 'subtotal': subtotal})
    return render_template('cart.html', items=items, total=total)

@app.route('/cart/add', methods=['POST'])
def cart_add():
    mid = request.form.get('menu_id')
    qty = int(request.form.get('qty',1))
    if not mid:
        return redirect(url_for('index'))
    cart = session.get('cart', {})
    cart[mid] = cart.get(mid, 0) + qty
    session['cart'] = cart
    return redirect(request.referrer or url_for('index'))

@app.route('/cart/remove', methods=['POST'])
def cart_remove():
    mid = request.form.get('menu_id')
    cart = session.get('cart', {})
    if mid in cart:
        cart.pop(mid)
        session['cart'] = cart
    return redirect(url_for('view_cart'))

# ---------------- Place order (persist to DB) ----------------
@app.route('/order/place', methods=['POST'])
def place_order():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    cart = session.get('cart', {})
    if not cart:
        return "Cart is empty", 400
    # compute total
    ids_tuple = tuple(cart.keys())
    placeholders = ','.join('?' for _ in ids_tuple)
    rows = query_db(f'SELECT * FROM menu_items WHERE id IN ({placeholders})', ids_tuple)
    total = 0
    for r in rows:
        qty = cart[str(r['id'])]
        total += qty * r['price']
    # create order
    order_id = execute_db('INSERT INTO orders (user_id, total) VALUES (?,?)', (session['user_id'], total))
    # add order items
    for r in rows:
        qty = cart[str(r['id'])]
        execute_db('INSERT INTO order_items (order_id, menu_item_id, quantity, price) VALUES (?,?,?,?)',
                   (order_id, r['id'], qty, r['price']))
    # clear cart
    session['cart'] = {}
    return redirect(url_for('orders'))



@app.route("/orders")
def orders_page():
    conn = sqlite3.connect(DB)
    c = conn.cursor()

    c.execute("SELECT * FROM orders ORDER BY id DESC")
    orders = c.fetchall()

    final_orders = []
    for order in orders:
        order_id, created_at, total = order

        c.execute("SELECT item_name, quantity, price FROM order_items WHERE order_id=?", (order_id,))
        items = c.fetchall()

        final_orders.append({
            "order": {
                "id": order_id,
                "created_at": created_at,
                "total": total
            },
            "items": [
                {"name": x[0], "quantity": x[1], "price": x[2]}
                for x in items
            ]
        })

    conn.close()
    return render_template("orders.html", orders=final_orders)




# ---------------- Run ----------------
if __name__ == '__main__':
    # Create database if missing (optional)
    if not os.path.exists(DATABASE):
        print('Database not found. Run init_db.py first to create database.db with sample data.')
    app.run(debug=True)
