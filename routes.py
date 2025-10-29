from flask import render_template, request, jsonify, session, redirect, url_for
from flask_login import login_user, logout_user, login_required, current_user
from app import app
from database import db
from models import User, Product, Order, OrderItem, CartItem, WishlistItem, Customer, Review
from datetime import datetime
import uuid
import stripe

def create_default_admin():
    admin = User.query.filter_by(username='admin').first()
    if not admin:
        admin = User(username='admin', email='admin@ptsquad.com', is_admin=True)
        admin.set_password('admin123')
        db.session.add(admin)
        db.session.commit()

def get_session_id():
    if 'session_id' not in session:
        session['session_id'] = str(uuid.uuid4())
    return session['session_id']

@app.route('/')
def index():
    products = Product.query.filter_by(is_new=True).limit(12).all()
    return render_template('index.html', products=products)

@app.route('/products')
def products():
    category = request.args.get('category', 'all')
    gender = request.args.get('gender', 'all')
    sort_by = request.args.get('sort', 'newest')
    
    query = Product.query
    
    if gender != 'all':
        query = query.filter_by(gender=gender)
    if category != 'all':
        query = query.filter_by(category=category)
    
    if sort_by == 'price_low':
        query = query.order_by(Product.price.asc())
    elif sort_by == 'price_high':
        query = query.order_by(Product.price.desc())
    else:
        query = query.order_by(Product.created_at.desc())
    
    products = query.all()
    return render_template('products.html', products=products)

@app.route('/product/<int:id>')
def product_detail(id):
    product = Product.query.get_or_404(id)
    reviews = Review.query.filter_by(product_id=id).order_by(Review.created_at.desc()).all()
    related_products = Product.query.filter(Product.id != id, Product.category == product.category).limit(4).all()
    return render_template('product_detail.html', product=product, reviews=reviews, related_products=related_products)

@app.route('/api/cart', methods=['GET'])
def get_cart():
    session_id = get_session_id()
    cart_items = CartItem.query.filter_by(session_id=session_id).all()
    items = []
    total = 0
    for item in cart_items:
        items.append({
            'id': item.id,
            'product_id': item.product_id,
            'name': item.product.name,
            'price': item.product.price,
            'quantity': item.quantity,
            'size': item.size,
            'color': item.color,
            'image': item.product.image_url,
            'subtotal': item.product.price * item.quantity
        })
        total += item.product.price * item.quantity
    return jsonify({'items': items, 'total': total})

@app.route('/api/cart/add', methods=['POST'])
def add_to_cart():
    data = request.json
    session_id = get_session_id()
    
    existing_item = CartItem.query.filter_by(
        session_id=session_id,
        product_id=data['product_id'],
        size=data.get('size'),
        color=data.get('color')
    ).first()
    
    if existing_item:
        existing_item.quantity += data.get('quantity', 1)
    else:
        cart_item = CartItem(
            session_id=session_id,
            product_id=data['product_id'],
            quantity=data.get('quantity', 1),
            size=data.get('size'),
            color=data.get('color')
        )
        db.session.add(cart_item)
    
    db.session.commit()
    return jsonify({'success': True, 'message': 'Added to cart'})

@app.route('/api/cart/update/<int:id>', methods=['PUT'])
def update_cart_item(id):
    data = request.json
    cart_item = CartItem.query.get_or_404(id)
    cart_item.quantity = data['quantity']
    db.session.commit()
    return jsonify({'success': True})

@app.route('/api/cart/remove/<int:id>', methods=['DELETE'])
def remove_from_cart(id):
    cart_item = CartItem.query.get_or_404(id)
    db.session.delete(cart_item)
    db.session.commit()
    return jsonify({'success': True})

@app.route('/cart')
def cart():
    return render_template('cart.html')

@app.route('/api/wishlist', methods=['GET'])
def get_wishlist():
    session_id = get_session_id()
    wishlist_items = WishlistItem.query.filter_by(session_id=session_id).all()
    items = []
    for item in wishlist_items:
        items.append({
            'id': item.id,
            'product_id': item.product_id,
            'name': item.product.name,
            'price': item.product.price,
            'image': item.product.image_url
        })
    return jsonify({'items': items})

@app.route('/api/wishlist/add', methods=['POST'])
def add_to_wishlist():
    data = request.json
    session_id = get_session_id()
    
    existing = WishlistItem.query.filter_by(session_id=session_id, product_id=data['product_id']).first()
    if not existing:
        wishlist_item = WishlistItem(session_id=session_id, product_id=data['product_id'])
        db.session.add(wishlist_item)
        db.session.commit()
    
    return jsonify({'success': True})

@app.route('/api/wishlist/remove/<int:id>', methods=['DELETE'])
def remove_from_wishlist(id):
    wishlist_item = WishlistItem.query.get_or_404(id)
    db.session.delete(wishlist_item)
    db.session.commit()
    return jsonify({'success': True})

@app.route('/wishlist')
def wishlist():
    return render_template('wishlist.html')

@app.route('/checkout')
def checkout():
    return render_template('checkout.html')

@app.route('/api/create-checkout-session', methods=['POST'])
def create_checkout_session():
    data = request.json
    session_id = get_session_id()
    cart_items = CartItem.query.filter_by(session_id=session_id).all()
    
    if not cart_items:
        return jsonify({'error': 'Cart is empty'}), 400
    
    line_items = []
    for item in cart_items:
        line_items.append({
            'price_data': {
                'currency': 'inr',
                'product_data': {
                    'name': item.product.name,
                    'description': f"Size: {item.size}, Color: {item.color}" if item.size else item.product.description[:100]
                },
                'unit_amount': int(item.product.price * 100),
            },
            'quantity': item.quantity,
        })
    
    try:
        checkout_session = stripe.checkout.Session.create(
            payment_method_types=['card'],
            line_items=line_items,
            mode='payment',
            success_url=request.host_url + 'order-confirmation?session_id={CHECKOUT_SESSION_ID}',
            cancel_url=request.host_url + 'cart',
        )
        return jsonify({'id': checkout_session.id})
    except Exception as e:
        return jsonify({'error': str(e)}), 400

@app.route('/order-confirmation')
def order_confirmation():
    session_id = request.args.get('session_id')
    return render_template('order_confirmation.html', session_id=session_id)

@app.route('/loyalty')
def loyalty():
    return render_template('loyalty.html')

@app.route('/about')
def about():
    return render_template('about.html')

@app.route('/contact')
def contact():
    return render_template('contact.html')

@app.route('/admin/login', methods=['GET', 'POST'])
def admin_login():
    if request.method == 'POST':
        data = request.json
        user = User.query.filter_by(username=data['username']).first()
        if user and user.check_password(data['password']) and user.is_admin:
            login_user(user)
            return jsonify({'success': True})
        return jsonify({'success': False, 'message': 'Invalid credentials'}), 401
    return render_template('admin/login.html')

@app.route('/admin/logout')
@login_required
def admin_logout():
    logout_user()
    return redirect(url_for('admin_login'))

@app.route('/admin')
@login_required
def admin_dashboard():
    total_products = Product.query.count()
    total_orders = Order.query.count()
    total_revenue = db.session.query(db.func.sum(Order.total_amount)).scalar() or 0
    recent_orders = Order.query.order_by(Order.created_at.desc()).limit(5).all()
    return render_template('admin/dashboard.html', 
                          total_products=total_products,
                          total_orders=total_orders,
                          total_revenue=total_revenue,
                          recent_orders=recent_orders)

@app.route('/admin/products')
@login_required
def admin_products():
    products = Product.query.all()
    return render_template('admin/products.html', products=products)

@app.route('/admin/api/products', methods=['POST'])
@login_required
def admin_create_product():
    data = request.json
    product = Product(
        name=data['name'],
        description=data.get('description'),
        price=float(data['price']),
        category=data.get('category'),
        gender=data.get('gender'),
        is_new=data.get('is_new', False),
        is_trending=data.get('is_trending', False),
        image_url=data.get('image_url'),
        image_url_2=data.get('image_url_2'),
        image_url_3=data.get('image_url_3'),
        stock=int(data.get('stock', 0)),
        sizes=data.get('sizes'),
        colors=data.get('colors'),
        free_shipping=data.get('free_shipping', False)
    )
    db.session.add(product)
    db.session.commit()
    return jsonify({'success': True, 'id': product.id})

@app.route('/admin/api/products/<int:id>', methods=['PUT'])
@login_required
def admin_update_product(id):
    product = Product.query.get_or_404(id)
    data = request.json
    
    product.name = data.get('name', product.name)
    product.description = data.get('description', product.description)
    product.price = float(data.get('price', product.price))
    product.category = data.get('category', product.category)
    product.gender = data.get('gender', product.gender)
    product.is_new = data.get('is_new', product.is_new)
    product.is_trending = data.get('is_trending', product.is_trending)
    product.image_url = data.get('image_url', product.image_url)
    product.image_url_2 = data.get('image_url_2', product.image_url_2)
    product.image_url_3 = data.get('image_url_3', product.image_url_3)
    product.stock = int(data.get('stock', product.stock))
    product.sizes = data.get('sizes', product.sizes)
    product.colors = data.get('colors', product.colors)
    product.free_shipping = data.get('free_shipping', product.free_shipping)
    
    db.session.commit()
    return jsonify({'success': True})

@app.route('/admin/api/products/<int:id>', methods=['DELETE'])
@login_required
def admin_delete_product(id):
    product = Product.query.get_or_404(id)
    db.session.delete(product)
    db.session.commit()
    return jsonify({'success': True})

@app.route('/admin/orders')
@login_required
def admin_orders():
    orders = Order.query.order_by(Order.created_at.desc()).all()
    return render_template('admin/orders.html', orders=orders)

def seed_sample_products():
    if Product.query.count() == 0:
        sample_products = [
            {
                'name': 'Classic Cotton T-Shirt - Off White',
                'description': 'Premium cotton t-shirt with perfect fit and exceptional comfort. Made for everyday wear.',
                'price': 1299,
                'category': 'tshirts',
                'gender': 'men',
                'is_new': True,
                'is_trending': True,
                'image_url': 'https://images.unsplash.com/photo-1521572163474-6864f9cf17ab?w=800',
                'image_url_2': 'https://images.unsplash.com/photo-1583743814966-8936f5b7be1a?w=800',
                'stock': 50,
                'sizes': 'XS,S,M,L,XL,XXL',
                'colors': 'Off White,Black,Navy',
                'free_shipping': True
            },
            {
                'name': 'Denim Jacket - Washed Blue',
                'description': 'Classic denim jacket with modern fit. Perfect for layering in any season.',
                'price': 3999,
                'category': 'jackets',
                'gender': 'men',
                'is_new': True,
                'is_trending': True,
                'image_url': 'https://images.unsplash.com/photo-1576995853123-5a10305d93c0?w=800',
                'image_url_2': 'https://images.unsplash.com/photo-1551028719-00167b16eac5?w=800',
                'stock': 30,
                'sizes': 'S,M,L,XL,XXL',
                'colors': 'Washed Blue,Black,Light Blue',
                'free_shipping': True
            },
            {
                'name': 'Slim Fit Chinos - Khaki',
                'description': 'Comfortable chinos with slim fit design. Versatile for both casual and formal occasions.',
                'price': 2499,
                'category': 'pants',
                'gender': 'men',
                'is_new': True,
                'image_url': 'https://images.unsplash.com/photo-1473966968600-fa801b869a1a?w=800',
                'stock': 40,
                'sizes': '28,30,32,34,36,38,40',
                'colors': 'Khaki,Navy,Black,Olive',
                'free_shipping': False
            },
            {
                'name': 'Oversized Hoodie - Charcoal',
                'description': 'Super comfortable oversized hoodie. Perfect for cozy days and streetwear style.',
                'price': 2799,
                'category': 'hoodies',
                'gender': 'men',
                'is_trending': True,
                'image_url': 'https://images.unsplash.com/photo-1556821840-3a63f95609a7?w=800',
                'image_url_2': 'https://images.unsplash.com/photo-1578587018452-892bacefd3f2?w=800',
                'stock': 35,
                'sizes': 'S,M,L,XL,XXL',
                'colors': 'Charcoal,Black,Navy,Cream',
                'free_shipping': True
            },
            {
                'name': 'Floral Print Dress - Coral',
                'description': 'Beautiful floral print dress perfect for summer occasions. Lightweight and breathable fabric.',
                'price': 3299,
                'category': 'dresses',
                'gender': 'women',
                'is_new': True,
                'is_trending': True,
                'image_url': 'https://images.unsplash.com/photo-1595777457583-95e059d581b8?w=800',
                'stock': 25,
                'sizes': '6,8,10,12,14,16',
                'colors': 'Coral,Blue,Green',
                'free_shipping': True
            },
            {
                'name': 'Knit Cardigan - Cream',
                'description': 'Cozy knit cardigan for layering. Soft material with elegant design.',
                'price': 2999,
                'category': 'knitwear',
                'gender': 'women',
                'is_new': True,
                'image_url': 'https://images.unsplash.com/photo-1434389677669-e08b4cac3105?w=800',
                'image_url_2': 'https://images.unsplash.com/photo-1591047139829-d91aecb6caea?w=800',
                'stock': 30,
                'sizes': '6,8,10,12,14,16',
                'colors': 'Cream,Black,Beige',
                'free_shipping': True
            },
            {
                'name': 'High-Waist Jeans - Vintage Blue',
                'description': 'Classic high-waist jeans with vintage wash. Comfortable fit with stretch.',
                'price': 2799,
                'category': 'denim',
                'gender': 'women',
                'is_trending': True,
                'image_url': 'https://images.unsplash.com/photo-1582418702059-97ebafb35d09?w=800',
                'stock': 45,
                'sizes': '24,26,28,30,32,34',
                'colors': 'Vintage Blue,Black,Light Wash',
                'free_shipping': False
            },
            {
                'name': 'Silk Blouse - Ivory',
                'description': 'Elegant silk blouse for professional and evening wear. Luxurious feel and drape.',
                'price': 3499,
                'category': 'tops',
                'gender': 'women',
                'is_new': True,
                'image_url': 'https://images.unsplash.com/photo-1485968579580-b6d095142e6e?w=800',
                'stock': 20,
                'sizes': '6,8,10,12,14,16',
                'colors': 'Ivory,Black,Navy',
                'free_shipping': True
            },
            {
                'name': 'Graphic Crew Neck - Black',
                'description': 'Bold graphic print on premium quality cotton. Make a statement.',
                'price': 1499,
                'category': 'tshirts',
                'gender': 'men',
                'is_new': True,
                'image_url': 'https://images.unsplash.com/photo-1503341455253-b2e723bb3dbb?w=800',
                'stock': 60,
                'sizes': 'XS,S,M,L,XL,XXL',
                'colors': 'Black,White,Navy',
                'free_shipping': False
            },
            {
                'name': 'Bomber Jacket - Olive',
                'description': 'Modern bomber jacket with classic silhouette. Water-resistant outer shell.',
                'price': 4499,
                'category': 'jackets',
                'gender': 'men',
                'is_trending': True,
                'image_url': 'https://images.unsplash.com/photo-1591047139829-d91aecb6caea?w=800',
                'stock': 25,
                'sizes': 'S,M,L,XL,XXL',
                'colors': 'Olive,Black,Navy',
                'free_shipping': True
            },
            {
                'name': 'Ankle Boots - Tan Leather',
                'description': 'Premium leather ankle boots. Comfortable and stylish for all occasions.',
                'price': 5999,
                'category': 'footwear',
                'gender': 'women',
                'is_new': True,
                'is_trending': True,
                'image_url': 'https://images.unsplash.com/photo-1543163521-1bf539c55dd2?w=800',
                'stock': 18,
                'sizes': '6,7,8,9,10',
                'colors': 'Tan,Black,Brown',
                'free_shipping': True
            },
            {
                'name': 'Wool Blend Coat - Camel',
                'description': 'Elegant wool blend coat for winter. Timeless design with superior warmth.',
                'price': 7999,
                'category': 'coats',
                'gender': 'women',
                'is_new': True,
                'image_url': 'https://images.unsplash.com/photo-1539533018447-63fcce2678e3?w=800',
                'stock': 15,
                'sizes': '6,8,10,12,14',
                'colors': 'Camel,Black,Navy',
                'free_shipping': True
            }
        ]
        
        for product_data in sample_products:
            product = Product(**product_data)
            db.session.add(product)
        
        db.session.commit()
