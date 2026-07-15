import sqlite3

conn = sqlite3.connect('database.db')
c = conn.cursor()

# Drop existing tables (safe for dev)
c.execute("DROP TABLE IF EXISTS users")
c.execute("DROP TABLE IF EXISTS restaurants")
c.execute("DROP TABLE IF EXISTS menu_items")
c.execute("DROP TABLE IF EXISTS favorites")
c.execute("DROP TABLE IF EXISTS orders")
c.execute("DROP TABLE IF EXISTS order_items")

# Create tables
c.execute('''
CREATE TABLE users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT,
    email TEXT UNIQUE,
    password TEXT
)
''')

c.execute('''
CREATE TABLE restaurants (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT,
    cuisine TEXT,
    rating REAL,
    image TEXT,
    description TEXT
)
''')

c.execute('''
CREATE TABLE menu_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    restaurant_id INTEGER,
    name TEXT,
    price INTEGER,
    FOREIGN KEY(restaurant_id) REFERENCES restaurants(id)
)
''')

c.execute('''
CREATE TABLE favorites (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER,
    restaurant_id INTEGER,
    FOREIGN KEY(user_id) REFERENCES users(id),
    FOREIGN KEY(restaurant_id) REFERENCES restaurants(id)
)
''')

c.execute('''
CREATE TABLE orders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER,
    total INTEGER,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY(user_id) REFERENCES users(id)
)
''')

c.execute('''
CREATE TABLE order_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id INTEGER,
    menu_item_id INTEGER,
    quantity INTEGER,
    price INTEGER,
    FOREIGN KEY(order_id) REFERENCES orders(id),
    FOREIGN KEY(menu_item_id) REFERENCES menu_items(id)
)
''')
c.execute('''
CREATE TABLE IF NOT EXISTS orders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT NOT NULL,
    total REAL NOT NULL
)
''')

c.execute('''
CREATE TABLE IF NOT EXISTS order_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id INTEGER,
    item_name TEXT,
    quantity INTEGER,
    price REAL,
    FOREIGN KEY (order_id) REFERENCES orders(id)
);
''')

# Seed restaurants
restaurants = [
    ('Burger Barn','Fast Food',4.2,'burger.jpg','Juicy burgers with fresh buns.'),
    ('Biryani Brothers','Biryani',4.7,'biryani.jpg','Slow-cooked biryanis full of flavor.'),
    ('Pizza Palace','Italian',4.4,'pizza.jpg','Wood-fired pizzas with fresh toppings.'),
    ('Sushi Central','Japanese',4.8,'sushi.jpg','Authentic sushi made by expert chefs.'),
]

c.executemany('INSERT INTO restaurants (name,cuisine,rating,image,description) VALUES (?,?,?,?,?)', restaurants)

# Seed menu items
menu_items = [
    (1,'Classic Burger',129),
    (1,'Cheese Burger',159),
    (2,'Hyderabadi Biryani',249),
    (2,'Lucknowi Biryani',279),
    (3,'Margherita',199),
    (3,'Pepperoni',229),
    (4,'Salmon Sushi',299),
    (4,'Tuna Sushi',319)
]
c.executemany('INSERT INTO menu_items (restaurant_id,name,price) VALUES (?,?,?)', menu_items)

# Create demo user (password: demo123)
from werkzeug.security import generate_password_hash
pw = generate_password_hash('demo123')
c.execute('INSERT INTO users (name,email,password) VALUES (?,?,?)', ('Demo User','demo@example.com',pw))

conn.commit()
conn.close()
print('Database initialized with sample data. Demo user: demo@example.com / demo123')
