from flask import Flask, render_template, request, redirect, url_for, flash, session, jsonify, g
from datetime import datetime, date, time, timedelta
from functools import wraps
from werkzeug.exceptions import HTTPException
import random
import string
import time as time_module
import threading
import re

EMAIL_REGEX = re.compile(r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$')

from config import Config
from models import db, User, Event, Show, Seat, Order, OrderItem, Review, Favorite, Coupon, UserCoupon, Notification

app = Flask(__name__)
app.config.from_object(Config)
db.init_app(app)

login_attempts = {}
login_attempts_lock = threading.Lock()

MAX_LOGIN_ATTEMPTS = 5
LOGIN_LOCKOUT_SECONDS = 300

def get_client_ip():
    if request.headers.getlist("X-Forwarded-For"):
        return request.headers.getlist("X-Forwarded-For")[0].split(',')[0].strip()
    return request.remote_addr

def check_login_attempts():
    ip = get_client_ip()
    with login_attempts_lock:
        now = datetime.now()
        if ip in login_attempts:
            attempt = login_attempts[ip]
            if attempt['count'] >= MAX_LOGIN_ATTEMPTS:
                if now - attempt['last_time'] < timedelta(seconds=LOGIN_LOCKOUT_SECONDS):
                    remaining = LOGIN_LOCKOUT_SECONDS - int((now - attempt['last_time']).total_seconds())
                    return False, f"登录尝试次数过多，请等待 {remaining} 秒后再试"
                else:
                    del login_attempts[ip]
    return True, None

def record_login_attempt(success=False):
    ip = get_client_ip()
    with login_attempts_lock:
        if success:
            if ip in login_attempts:
                del login_attempts[ip]
        else:
            now = datetime.now()
            if ip in login_attempts:
                login_attempts[ip]['count'] += 1
                login_attempts[ip]['last_time'] = now
            else:
                login_attempts[ip] = {
                    'count': 1,
                    'last_time': now
                }

def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            flash('请先登录', 'error')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not session.get('is_admin', False):
            flash('请先以管理员身份登录', 'error')
            return redirect(url_for('admin_login'))
        return f(*args, **kwargs)
    return decorated_function

@app.before_request
def before_request():
    g.is_admin = session.get('is_admin', False)
    g.user_id = session.get('user_id', None)

def generate_order_number():
    timestamp = datetime.now().strftime('%Y%m%d%H%M%S')
    random_str = ''.join(random.choices(string.ascii_uppercase + string.digits, k=6))
    return f'TK{timestamp}{random_str}'

def generate_coupon_code():
    return ''.join(random.choices(string.ascii_uppercase + string.digits, k=8))

def calculate_discount(original_price, coupon=None, member_discount=1.0):
    coupon_discount = 0
    final_price = original_price
    
    if coupon:
        if coupon.coupon_type == 'fixed':
            if original_price >= coupon.min_amount:
                coupon_discount = min(coupon.discount_value, original_price)
                if coupon.max_discount:
                    coupon_discount = min(coupon_discount, coupon.max_discount)
        elif coupon.coupon_type == 'percent':
            if original_price >= coupon.min_amount:
                coupon_discount = original_price * (1 - coupon.discount_value / 100)
                if coupon.max_discount:
                    coupon_discount = min(coupon_discount, coupon.max_discount)
                coupon_discount = round(coupon_discount, 2)
    
    discount_before_member = original_price - coupon_discount
    member_discount_amount = discount_before_member * (1 - member_discount)
    final_price = discount_before_member - member_discount_amount
    
    final_price = max(0, round(final_price, 2))
    total_discount = original_price - final_price
    
    return {
        'original_price': original_price,
        'coupon_discount': coupon_discount,
        'member_discount_amount': member_discount_amount,
        'total_discount': total_discount,
        'final_price': final_price
    }

def create_notification(user_id, notification_type, title, content=None, related_event_id=None, related_order_id=None):
    notification = Notification(
        user_id=user_id,
        notification_type=notification_type,
        title=title,
        content=content,
        related_event_id=related_event_id,
        related_order_id=related_order_id
    )
    db.session.add(notification)
    return notification

def get_unread_notification_count(user_id):
    return Notification.query.filter_by(user_id=user_id, is_read=False).count()

def is_favorite(user_id, event_id):
    return Favorite.query.filter_by(user_id=user_id, event_id=event_id).first() is not None

def update_event_rating(event_id):
    reviews = Review.query.filter_by(event_id=event_id).all()
    if not reviews:
        return
    
    event = Event.query.get(event_id)
    if event:
        event.review_count = len(reviews)
        event.average_rating = round(sum(r.rating for r in reviews) / len(reviews), 1)
        db.session.commit()

@app.context_processor
def inject_notifications():
    if 'user_id' in session:
        unread_count = get_unread_notification_count(session['user_id'])
        return {'unread_notification_count': unread_count}
    return {'unread_notification_count': 0}

def init_database():
    from sqlalchemy import inspect
    
    inspector = inspect(db.engine)
    tables = inspector.get_table_names()
    
    if 'seat' not in tables:
        db.create_all()
        print('数据库表创建完成！')
    
    try:
        db.session.query(Seat).first()
    except Exception as e:
        print(f"警告：数据库表结构不匹配，需要重建数据库。")
        print(f"错误信息：{e}")
        db.session.rollback()
        return
    
    if not Event.query.first():
        events = [
            {
                'title': '莫扎特交响乐之夜',
                'description': '经典莫扎特交响乐专场演出，由著名交响乐团演奏。包含第40号交响曲、第41号交响曲等经典曲目。',
                'category': '音乐会',
                'image_url': 'https://trae-api-cn.mchost.guru/api/ide/v1/text_to_image?prompt=symphony%20orchestra%20performing%20classical%20music%20on%20stage%20with%20spotlights&image_size=landscape_16_9',
                'price': 280.0,
                'duration': '120分钟'
            },
            {
                'title': '现代舞剧《城市之光》',
                'description': '一部展现都市生活的现代舞剧，通过舞蹈语言讲述城市中人们的故事与情感。',
                'category': '舞蹈',
                'image_url': 'https://trae-api-cn.mchost.guru/api/ide/v1/text_to_image?prompt=modern%20dance%20performance%20on%20stage%20with%20dramatic%20lighting&image_size=landscape_16_9',
                'price': 320.0,
                'duration': '90分钟'
            },
            {
                'title': '话剧《雷雨》经典重演',
                'description': '曹禺经典话剧《雷雨》，讲述一个封建大家族的悲剧故事。',
                'category': '话剧',
                'image_url': 'https://trae-api-cn.mchost.guru/api/ide/v1/text_to_image?prompt=theatrical%20drama%20stage%20with%20actors%20performing%20classic%20play&image_size=landscape_16_9',
                'price': 180.0,
                'duration': '150分钟'
            },
            {
                'title': '儿童音乐剧《魔法森林》',
                'description': '适合全家观看的儿童音乐剧，讲述小动物们在魔法森林中的冒险故事。',
                'category': '儿童剧',
                'image_url': 'https://trae-api-cn.mchost.guru/api/ide/v1/text_to_image?prompt=colorful%20children%20musical%20theater%20with%20animals%20costumes%20on%20stage&image_size=landscape_16_9',
                'price': 120.0,
                'duration': '80分钟'
            },
            {
                'title': '京剧名家演唱会',
                'description': '汇集多位京剧表演艺术家，演唱经典京剧选段，包括《贵妃醉酒》《霸王别姬》等。',
                'category': '戏曲',
                'image_url': 'https://trae-api-cn.mchost.guru/api/ide/v1/text_to_image?prompt=traditional%20chinese%20peking%20opera%20performance%20with%20colorful%20costumes&image_size=landscape_16_9',
                'price': 250.0,
                'duration': '120分钟'
            },
            {
                'title': '摇滚音乐节',
                'description': '多支摇滚乐队轮番登场，带来最震撼的现场音乐体验。',
                'category': '音乐会',
                'image_url': 'https://trae-api-cn.mchost.guru/api/ide/v1/text_to_image?prompt=rock%20music%20festival%20concert%20with%20band%20on%20stage%20and%20crowd&image_size=landscape_16_9',
                'price': 380.0,
                'duration': '180分钟'
            }
        ]
        
        for event_data in events:
            event = Event(**event_data)
            db.session.add(event)
        
        db.session.commit()
        
        events = Event.query.all()
        
        for i, event in enumerate(events):
            show_dates = [
                (date(2026, 5, 15 + i), time(19, 30), '国家大剧院音乐厅'),
                (date(2026, 5, 16 + i), time(14, 00), '国家大剧院音乐厅'),
                (date(2026, 5, 17 + i), time(19, 30), '国家大剧院音乐厅'),
            ]
            
            for show_date, show_time, venue in show_dates:
                show = Show(
                    event_id=event.id,
                    date=show_date,
                    time=show_time,
                    venue=venue,
                    total_seats=100,
                    available_seats=100
                )
                db.session.add(show)
        
        db.session.commit()
        
        shows = Show.query.all()
        
        for show in shows:
            rows = ['A', 'B', 'C', 'D', 'E', 'F', 'G', 'H', 'I', 'J']
            for row in rows:
                for seat_num in range(1, 11):
                    if row in ['A', 'B', 'C']:
                        price = show.event.price * 1.5
                    elif row in ['D', 'E', 'F', 'G']:
                        price = show.event.price
                    else:
                        price = show.event.price * 0.8
                    
                    seat = Seat(
                        show_id=show.id,
                        row=row,
                        number=seat_num,
                        is_available=True,
                        price=round(price, 2)
                    )
                    db.session.add(seat)
        
        db.session.commit()
        print('数据库初始化完成！')
    else:
        print('数据库已有数据，跳过初始化。')

@app.context_processor
def inject_now():
    return {'now': datetime.now()}

@app.route('/')
def index():
    events = Event.query.order_by(Event.created_at.desc()).all()
    categories = db.session.query(Event.category).distinct().all()
    categories = [c[0] for c in categories]
    return render_template('index.html', events=events, categories=categories)

@app.route('/events')
def events():
    category = request.args.get('category', '')
    if category:
        events = Event.query.filter_by(category=category).order_by(Event.created_at.desc()).all()
    else:
        events = Event.query.order_by(Event.created_at.desc()).all()
    
    categories = db.session.query(Event.category).distinct().all()
    categories = [c[0] for c in categories]
    return render_template('events.html', events=events, categories=categories, current_category=category)

@app.route('/event/<int:event_id>')
def event_detail(event_id):
    event = Event.query.get_or_404(event_id)
    shows = Show.query.filter_by(event_id=event_id).order_by(Show.date, Show.time).all()
    
    is_favorite = False
    if 'user_id' in session:
        is_favorite = Favorite.query.filter_by(
            user_id=session['user_id'],
            event_id=event_id
        ).first() is not None
    
    reviews = Review.query.filter_by(event_id=event_id).order_by(Review.created_at.desc()).limit(10).all()
    
    return render_template('event_detail.html', event=event, shows=shows,
                          is_favorite=is_favorite, reviews=reviews)

@app.route('/show/<int:show_id>')
def show_detail(show_id):
    show = Show.query.get_or_404(show_id)
    event = show.event
    
    seats = Seat.query.filter_by(show_id=show_id).order_by(Seat.row, Seat.number).all()
    
    seats_by_row = {}
    for seat in seats:
        if seat.row not in seats_by_row:
            seats_by_row[seat.row] = []
        seats_by_row[seat.row].append(seat)
    
    sorted_rows = sorted(seats_by_row.keys())
    
    current_user = None
    available_coupons = []
    
    if 'user_id' in session:
        current_user = User.query.get(session['user_id'])
        
        now = datetime.now()
        user_coupons = UserCoupon.query.filter_by(
            user_id=session['user_id'],
            status='unused'
        ).all()
        
        for uc in user_coupons:
            coupon = uc.coupon
            if coupon and coupon.start_date <= now <= coupon.end_date and coupon.is_active:
                if coupon.used_quantity < coupon.total_quantity:
                    available_coupons.append(uc)
    
    return render_template('show_detail.html', show=show, event=event, 
                          seats_by_row=seats_by_row, sorted_rows=sorted_rows,
                          current_user=current_user, available_coupons=available_coupons)

@app.route('/register', methods=['GET', 'POST'])
def register():
    if 'user_id' in session:
        return redirect(url_for('index'))
    
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        email = request.form.get('email', '').strip()
        password = request.form.get('password', '')
        confirm_password = request.form.get('confirm_password', '')
        phone = request.form.get('phone', '').strip()
        
        if not all([username, email, password]):
            flash('请填写所有必填项', 'error')
            return redirect(url_for('register'))
        
        if password != confirm_password:
            flash('两次输入的密码不一致', 'error')
            return redirect(url_for('register'))
        
        if User.query.filter_by(username=username).first():
            flash('用户名已被注册', 'error')
            return redirect(url_for('register'))
        
        if User.query.filter_by(email=email).first():
            flash('邮箱已被注册', 'error')
            return redirect(url_for('register'))
        
        user = User(
            username=username,
            email=email,
            phone=phone
        )
        user.set_password(password)
        
        db.session.add(user)
        db.session.commit()
        
        flash('注册成功，请登录', 'success')
        return redirect(url_for('login'))
    
    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if 'user_id' in session:
        return redirect(url_for('index'))
    
    if request.method == 'POST':
        allowed, message = check_login_attempts()
        if not allowed:
            flash(message, 'error')
            return redirect(url_for('login'))
        
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')
        
        if not all([username, password]):
            flash('请填写用户名和密码', 'error')
            return redirect(url_for('login'))
        
        time_module.sleep(0.1)
        
        user = User.query.filter_by(username=username).first()
        
        if user and user.check_password(password):
            record_login_attempt(success=True)
            session['user_id'] = user.id
            session['username'] = user.username
            session['is_admin'] = False
            flash('登录成功', 'success')
            return redirect(url_for('index'))
        else:
            record_login_attempt(success=False)
            time_module.sleep(0.5)
            flash('用户名或密码错误', 'error')
            return redirect(url_for('login'))
    
    return render_template('login.html')

@app.route('/admin/login', methods=['GET', 'POST'])
def admin_login():
    if 'is_admin' in session and session['is_admin']:
        return redirect(url_for('admin_dashboard'))
    
    if request.method == 'POST':
        allowed, message = check_login_attempts()
        if not allowed:
            flash(message, 'error')
            return redirect(url_for('admin_login'))
        
        password = request.form.get('password', '')
        
        time_module.sleep(0.1)
        
        if password == app.config['ADMIN_PASSWORD']:
            record_login_attempt(success=True)
            session['is_admin'] = True
            flash('管理员登录成功', 'success')
            return redirect(url_for('admin_dashboard'))
        else:
            record_login_attempt(success=False)
            time_module.sleep(1.0)
            flash('管理员密码错误', 'error')
            return redirect(url_for('admin_login'))
    
    return render_template('admin_login.html')

@app.route('/logout')
def logout():
    session.clear()
    flash('已退出登录', 'success')
    return redirect(url_for('index'))

@app.route('/profile', methods=['GET', 'POST'])
@login_required
def profile():
    user = User.query.get_or_404(session['user_id'])
    
    if request.method == 'POST':
        email = request.form.get('email', '').strip()
        phone = request.form.get('phone', '').strip()
        current_password = request.form.get('current_password', '')
        new_password = request.form.get('new_password', '')
        confirm_password = request.form.get('confirm_password', '')
        
        errors = {}
        
        if not email:
            errors['email'] = '邮箱不能为空'
        elif not EMAIL_REGEX.match(email):
            errors['email'] = '邮箱格式不正确，请输入有效的邮箱地址'
        else:
            existing_user = User.query.filter_by(email=email).first()
            if existing_user and existing_user.id != user.id:
                errors['email'] = '邮箱已被其他账户使用'
        
        password_change_attempted = new_password or current_password or confirm_password
        if password_change_attempted:
            if new_password:
                if not current_password:
                    errors['current_password'] = '修改密码必须验证当前密码'
                elif not user.check_password(current_password):
                    errors['current_password'] = '当前密码错误，请重新输入'
                
                if len(new_password) < 6:
                    errors['new_password'] = '新密码长度不能少于6位'
                elif new_password != confirm_password:
                    errors['confirm_password'] = '两次输入的新密码不一致'
            elif current_password or confirm_password:
                if not new_password:
                    errors['new_password'] = '请输入新密码'
        
        if errors:
            for field, message in errors.items():
                flash(message, 'error')
            return render_template('profile.html', user=user, errors=errors,
                                   email=email, phone=phone)
        
        user.email = email
        user.phone = phone
        
        if new_password:
            user.set_password(new_password)
            flash('密码修改成功', 'success')
        
        db.session.commit()
        if not new_password:
            flash('个人信息更新成功', 'success')
        return redirect(url_for('profile'))
    
    errors = request.args.get('errors', {})
    return render_template('profile.html', user=user, errors=errors)

@app.route('/book', methods=['POST'])
@login_required
def book_tickets():
    show_id = request.form.get('show_id', type=int)
    selected_seats = request.form.getlist('seats')
    user_coupon_id = request.form.get('user_coupon_id', type=int)
    
    if not show_id or not selected_seats:
        flash('请选择座位', 'error')
        return redirect(url_for('show_detail', show_id=show_id))
    
    seat_ids = [int(s) for s in selected_seats]
    seat_count = len(seat_ids)
    user_id = session['user_id']
    
    try:
        show = Show.query.get_or_404(show_id)
        user = User.query.get(user_id)
        
        if show.available_seats < seat_count:
            flash('座位不足，请重新选择', 'error')
            return redirect(url_for('show_detail', show_id=show_id))
        
        seat_objects = db.session.query(Seat).filter(
            Seat.id.in_(seat_ids),
            Seat.show_id == show_id,
            Seat.is_available == True
        ).with_for_update().all()
        
        if len(seat_objects) != seat_count:
            db.session.rollback()
            flash('部分座位已被他人购买，请重新选择', 'error')
            return redirect(url_for('show_detail', show_id=show_id))
        
        original_price = sum(seat.price for seat in seat_objects)
        
        user_coupon = None
        if user_coupon_id:
            user_coupon = UserCoupon.query.filter_by(
                id=user_coupon_id,
                user_id=user_id,
                status='unused'
            ).first()
        
        coupon = None
        if user_coupon:
            coupon = user_coupon.coupon
        
        discount_result = calculate_discount(
            original_price, 
            coupon, 
            user.member_discount
        )
        
        points_earned = int(discount_result['final_price'] // 10)
        
        order = Order(
            order_number=generate_order_number(),
            user_id=user_id,
            show_id=show_id,
            user_coupon_id=user_coupon_id if user_coupon else None,
            original_price=original_price,
            coupon_discount=discount_result['coupon_discount'],
            member_discount=discount_result['member_discount_amount'],
            total_price=discount_result['final_price'],
            points_earned=points_earned,
            status='confirmed'
        )
        
        db.session.add(order)
        db.session.flush()
        
        for seat in seat_objects:
            seat.is_available = False
            
            order_item = OrderItem(
                order_id=order.id,
                seat_id=seat.id,
                price=seat.price
            )
            db.session.add(order_item)
        
        show.available_seats = show.available_seats - seat_count
        
        user.points += points_earned
        
        if user_coupon:
            user_coupon.status = 'used'
            user_coupon.used_at = datetime.now()
            user_coupon.order_id = order.id
            
            coupon = user_coupon.coupon
            coupon.used_quantity += 1
        
        create_notification(
            user_id=user_id,
            notification_type='order_confirm',
            title='购票成功',
            content=f'您已成功购买 {show.event.title} 演出票，订单号：{order.order_number}',
            related_event_id=show.event_id,
            related_order_id=order.id
        )
        
        db.session.commit()
        
        flash(f'购票成功！订单号：{order.order_number}，获得{points_earned}积分', 'success')
        return redirect(url_for('order_detail', order_id=order.id))
        
    except Exception as e:
        db.session.rollback()
        app.logger.error(f"购票失败: {str(e)}", exc_info=True)
        flash('购票失败，请稍后重试', 'error')
        return redirect(url_for('show_detail', show_id=show_id))

@app.route('/api/check-seats', methods=['POST'])
@login_required
def check_seats():
    show_id = request.json.get('show_id')
    seat_ids = request.json.get('seat_ids', [])
    
    if not show_id or not seat_ids:
        return jsonify({'available': False, 'message': '参数错误'})
    
    available = db.session.query(Seat).filter(
        Seat.id.in_(seat_ids),
        Seat.show_id == show_id,
        Seat.is_available == True
    ).count() == len(seat_ids)
    
    return jsonify({'available': available})

@app.route('/api/calculate-discount', methods=['POST'])
@login_required
def api_calculate_discount():
    original_price = request.json.get('original_price', 0)
    user_coupon_id = request.json.get('user_coupon_id')
    
    user = User.query.get(session['user_id'])
    user_coupon = None
    
    if user_coupon_id:
        user_coupon = UserCoupon.query.filter_by(
            id=user_coupon_id,
            user_id=session['user_id'],
            status='unused'
        ).first()
    
    coupon = None
    if user_coupon:
        coupon = user_coupon.coupon
    
    result = calculate_discount(original_price, coupon, user.member_discount)
    
    return jsonify(result)

@app.route('/orders')
@login_required
def orders():
    orders = Order.query.filter_by(user_id=session['user_id']).order_by(Order.created_at.desc()).all()
    return render_template('orders.html', orders=orders)

@app.route('/order/<int:order_id>')
@login_required
def order_detail(order_id):
    order = Order.query.get_or_404(order_id)
    
    if order.user_id != session['user_id'] and not session.get('is_admin', False):
        flash('无权查看此订单', 'error')
        return redirect(url_for('orders'))
    
    return render_template('order_detail.html', order=order)

@app.route('/admin')
@admin_required
def admin_dashboard():
    events = Event.query.count()
    shows = Show.query.count()
    users = User.query.count()
    orders = Order.query.count()
    total_sales = db.session.query(db.func.sum(Order.total_price)).scalar() or 0
    
    recent_orders = Order.query.order_by(Order.created_at.desc()).limit(10).all()
    
    return render_template('admin/dashboard.html', 
                          events=events, shows=shows, users=users, orders=orders,
                          total_sales=total_sales, recent_orders=recent_orders)

@app.route('/admin/events')
@admin_required
def admin_events():
    events = Event.query.order_by(Event.created_at.desc()).all()
    return render_template('admin/events.html', events=events)

@app.route('/admin/event/add', methods=['GET', 'POST'])
@admin_required
def admin_add_event():
    if request.method == 'POST':
        title = request.form.get('title', '').strip()
        description = request.form.get('description', '').strip()
        category = request.form.get('category', '').strip()
        image_url = request.form.get('image_url', '').strip()
        price = request.form.get('price', type=float)
        duration = request.form.get('duration', '').strip()
        
        if not all([title, description, category, price]):
            flash('请填写所有必填项', 'error')
            return redirect(url_for('admin_add_event'))
        
        event = Event(
            title=title,
            description=description,
            category=category,
            image_url=image_url,
            price=price,
            duration=duration
        )
        
        db.session.add(event)
        db.session.commit()
        
        flash('演出信息添加成功', 'success')
        return redirect(url_for('admin_events'))
    
    return render_template('admin/event_form.html', event=None)

@app.route('/admin/event/<int:event_id>/edit', methods=['GET', 'POST'])
@admin_required
def admin_edit_event(event_id):
    event = Event.query.get_or_404(event_id)
    
    if request.method == 'POST':
        event.title = request.form.get('title', '').strip()
        event.description = request.form.get('description', '').strip()
        event.category = request.form.get('category', '').strip()
        event.image_url = request.form.get('image_url', '').strip()
        event.price = request.form.get('price', type=float)
        event.duration = request.form.get('duration', '').strip()
        
        db.session.commit()
        flash('演出信息更新成功', 'success')
        return redirect(url_for('admin_events'))
    
    return render_template('admin/event_form.html', event=event)

@app.route('/admin/event/<int:event_id>/delete', methods=['POST'])
@admin_required
def admin_delete_event(event_id):
    event = Event.query.get_or_404(event_id)
    
    db.session.delete(event)
    db.session.commit()
    
    flash('演出信息已删除', 'success')
    return redirect(url_for('admin_events'))

@app.route('/admin/shows')
@admin_required
def admin_shows():
    shows = Show.query.order_by(Show.date, Show.time).all()
    return render_template('admin/shows.html', shows=shows)

@app.route('/admin/show/add', methods=['GET', 'POST'])
@admin_required
def admin_add_show():
    events = Event.query.all()
    
    if request.method == 'POST':
        event_id = request.form.get('event_id', type=int)
        date_str = request.form.get('date', '').strip()
        time_str = request.form.get('time', '').strip()
        venue = request.form.get('venue', '').strip()
        total_seats = request.form.get('total_seats', type=int, default=100)
        
        if not all([event_id, date_str, time_str, venue]):
            flash('请填写所有必填项', 'error')
            return redirect(url_for('admin_add_show'))
        
        try:
            show_date = datetime.strptime(date_str, '%Y-%m-%d').date()
            show_time = datetime.strptime(time_str, '%H:%M').time()
        except ValueError:
            flash('日期或时间格式错误', 'error')
            return redirect(url_for('admin_add_show'))
        
        show = Show(
            event_id=event_id,
            date=show_date,
            time=show_time,
            venue=venue,
            total_seats=total_seats,
            available_seats=total_seats
        )
        
        db.session.add(show)
        db.session.commit()
        
        rows = ['A', 'B', 'C', 'D', 'E', 'F', 'G', 'H', 'I', 'J']
        for row in rows:
            for seat_num in range(1, 11):
                event = Event.query.get(event_id)
                if row in ['A', 'B', 'C']:
                    price = event.price * 1.5
                elif row in ['D', 'E', 'F', 'G']:
                    price = event.price
                else:
                    price = event.price * 0.8
                
                seat = Seat(
                    show_id=show.id,
                    row=row,
                    number=seat_num,
                    is_available=True,
                    price=round(price, 2)
                )
                db.session.add(seat)
        
        db.session.commit()
        
        flash('场次添加成功', 'success')
        return redirect(url_for('admin_shows'))
    
    return render_template('admin/show_form.html', show=None, events=events)

@app.route('/admin/show/<int:show_id>/edit', methods=['GET', 'POST'])
@admin_required
def admin_edit_show(show_id):
    show = Show.query.get_or_404(show_id)
    events = Event.query.all()
    
    if request.method == 'POST':
        show.event_id = request.form.get('event_id', type=int)
        show.venue = request.form.get('venue', '').strip()
        
        date_str = request.form.get('date', '').strip()
        time_str = request.form.get('time', '').strip()
        
        try:
            if date_str:
                show.date = datetime.strptime(date_str, '%Y-%m-%d').date()
            if time_str:
                show.time = datetime.strptime(time_str, '%H:%M').time()
        except ValueError:
            flash('日期或时间格式错误', 'error')
            return redirect(url_for('admin_edit_show', show_id=show_id))
        
        db.session.commit()
        flash('场次更新成功', 'success')
        return redirect(url_for('admin_shows'))
    
    return render_template('admin/show_form.html', show=show, events=events)

@app.route('/admin/show/<int:show_id>/delete', methods=['POST'])
@admin_required
def admin_delete_show(show_id):
    show = Show.query.get_or_404(show_id)
    
    db.session.delete(show)
    db.session.commit()
    
    flash('场次已删除', 'success')
    return redirect(url_for('admin_shows'))

@app.route('/admin/orders')
@admin_required
def admin_orders():
    orders = Order.query.order_by(Order.created_at.desc()).all()
    return render_template('admin/orders.html', orders=orders)

@app.route('/admin/users')
@admin_required
def admin_users():
    users = User.query.order_by(User.created_at.desc()).all()
    return render_template('admin/users.html', users=users)

@app.route('/api/favorite/<int:event_id>', methods=['POST'])
@login_required
def toggle_favorite(event_id):
    user_id = session['user_id']
    event = Event.query.get_or_404(event_id)
    
    favorite = Favorite.query.filter_by(user_id=user_id, event_id=event_id).first()
    
    if favorite:
        db.session.delete(favorite)
        db.session.commit()
        return jsonify({'success': True, 'is_favorite': False})
    else:
        favorite = Favorite(
            user_id=user_id,
            event_id=event_id,
            notify_on_sale=True,
            notify_on_available=True
        )
        db.session.add(favorite)
        db.session.commit()
        return jsonify({'success': True, 'is_favorite': True})

@app.route('/favorites')
@login_required
def favorites():
    user_id = session['user_id']
    favorites = Favorite.query.filter_by(user_id=user_id).order_by(Favorite.created_at.desc()).all()
    return render_template('favorites.html', favorites=favorites)

@app.route('/review/<int:order_id>', methods=['GET', 'POST'])
@login_required
def write_review(order_id):
    user_id = session['user_id']
    order = Order.query.get_or_404(order_id)
    
    if order.user_id != user_id:
        flash('无权评价此订单', 'error')
        return redirect(url_for('orders'))
    
    if order.review:
        flash('您已评价过此订单', 'warning')
        return redirect(url_for('order_detail', order_id=order_id))
    
    if request.method == 'POST':
        rating = request.form.get('rating', type=int)
        content = request.form.get('content', '').strip()
        is_anonymous = request.form.get('is_anonymous') == 'on'
        
        if not rating or rating < 1 or rating > 5:
            flash('请选择评分', 'error')
            return redirect(url_for('write_review', order_id=order_id))
        
        if not content:
            flash('请填写评价内容', 'error')
            return redirect(url_for('write_review', order_id=order_id))
        
        review = Review(
            user_id=user_id,
            event_id=order.show.event_id,
            order_id=order_id,
            rating=rating,
            content=content,
            is_anonymous=is_anonymous
        )
        
        db.session.add(review)
        db.session.commit()
        
        update_event_rating(order.show.event_id)
        
        flash('评价提交成功', 'success')
        return redirect(url_for('order_detail', order_id=order_id))
    
    return render_template('review_form.html', order=order)

@app.route('/notifications')
@login_required
def notifications():
    user_id = session['user_id']
    notifications = Notification.query.filter_by(user_id=user_id).order_by(Notification.created_at.desc()).all()
    
    unread = Notification.query.filter_by(user_id=user_id, is_read=False).all()
    for notification in unread:
        notification.is_read = True
        notification.read_at = datetime.now()
    
    db.session.commit()
    
    return render_template('notifications.html', notifications=notifications)

@app.route('/coupons')
@login_required
def my_coupons():
    user_id = session['user_id']
    now = datetime.now()
    
    user_coupons = UserCoupon.query.filter_by(user_id=user_id).order_by(UserCoupon.obtained_at.desc()).all()
    
    available_coupons = []
    for uc in user_coupons:
        if uc.status == 'unused':
            coupon = uc.coupon
            if coupon and coupon.start_date <= now <= coupon.end_date and coupon.is_active:
                available_coupons.append(uc)
    
    return render_template('coupons.html', user_coupons=user_coupons, available_coupons=available_coupons)

@app.route('/api/claim-coupon', methods=['POST'])
@login_required
def claim_coupon():
    user_id = session['user_id']
    code = request.json.get('code', '').strip().upper()
    
    if not code:
        return jsonify({'success': False, 'message': '请输入优惠券码'})
    
    coupon = Coupon.query.filter_by(code=code).first()
    
    if not coupon:
        return jsonify({'success': False, 'message': '优惠券不存在'})
    
    now = datetime.now()
    if not coupon.is_active or now < coupon.start_date or now > coupon.end_date:
        return jsonify({'success': False, 'message': '优惠券不可用或已过期'})
    
    if coupon.used_quantity >= coupon.total_quantity:
        return jsonify({'success': False, 'message': '优惠券已被领取完'})
    
    existing = UserCoupon.query.filter_by(user_id=user_id, coupon_id=coupon.id).first()
    if existing:
        return jsonify({'success': False, 'message': '您已领取过此优惠券'})
    
    user_count = UserCoupon.query.filter_by(user_id=user_id, coupon_id=coupon.id).count()
    if user_count >= coupon.per_user_limit:
        return jsonify({'success': False, 'message': f'每人限领{coupon.per_user_limit}张'})
    
    user_coupon = UserCoupon(
        user_id=user_id,
        coupon_id=coupon.id,
        status='unused'
    )
    
    db.session.add(user_coupon)
    db.session.commit()
    
    return jsonify({'success': True, 'message': f'成功领取：{coupon.name}'})

@app.route('/admin/coupons')
@admin_required
def admin_coupons():
    coupons = Coupon.query.order_by(Coupon.created_at.desc()).all()
    return render_template('admin/coupons.html', coupons=coupons)

@app.route('/admin/coupon/add', methods=['GET', 'POST'])
@admin_required
def admin_add_coupon():
    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        coupon_type = request.form.get('coupon_type', '')
        discount_value = request.form.get('discount_value', type=float)
        min_amount = request.form.get('min_amount', type=float, default=0)
        max_discount = request.form.get('max_discount', type=float)
        total_quantity = request.form.get('total_quantity', type=int, default=100)
        per_user_limit = request.form.get('per_user_limit', type=int, default=1)
        start_date_str = request.form.get('start_date', '')
        end_date_str = request.form.get('end_date', '')
        
        if not all([name, coupon_type, discount_value, start_date_str, end_date_str]):
            flash('请填写所有必填项', 'error')
            return redirect(url_for('admin_add_coupon'))
        
        try:
            start_date = datetime.strptime(start_date_str, '%Y-%m-%dT%H:%M')
            end_date = datetime.strptime(end_date_str, '%Y-%m-%dT%H:%M')
        except ValueError:
            flash('日期格式错误', 'error')
            return redirect(url_for('admin_add_coupon'))
        
        code = generate_coupon_code()
        
        coupon = Coupon(
            code=code,
            name=name,
            coupon_type=coupon_type,
            discount_value=discount_value,
            min_amount=min_amount,
            max_discount=max_discount,
            total_quantity=total_quantity,
            per_user_limit=per_user_limit,
            start_date=start_date,
            end_date=end_date
        )
        
        db.session.add(coupon)
        db.session.commit()
        
        flash(f'优惠券创建成功！优惠券码：{code}', 'success')
        return redirect(url_for('admin_coupons'))
    
    return render_template('admin/coupon_form.html', coupon=None)

@app.route('/api/check-review-eligible/<int:order_id>')
@login_required
def check_review_eligible(order_id):
    user_id = session['user_id']
    order = Order.query.get_or_404(order_id)
    
    if order.user_id != user_id:
        return jsonify({'eligible': False, 'message': '无权评价'})
    
    if order.review:
        return jsonify({'eligible': False, 'message': '已评价'})
    
    return jsonify({'eligible': True})

@app.errorhandler(Exception)
def handle_exception(e):
    db.session.rollback()
    
    if isinstance(e, HTTPException):
        return e
    
    app.logger.error(f"未捕获的异常: {str(e)}", exc_info=True)
    
    if request.accept_mimetypes.accept_json and not request.accept_mimetypes.accept_html:
        response = jsonify({
            'error': '服务器内部错误',
            'message': '操作失败，请稍后重试'
        })
        response.status_code = 500
        return response
    
    flash('操作失败，请稍后重试', 'error')
    
    referrer = request.referrer
    if referrer:
        return redirect(referrer)
    return redirect(url_for('index'))

@app.errorhandler(404)
def page_not_found(e):
    if request.accept_mimetypes.accept_json and not request.accept_mimetypes.accept_html:
        response = jsonify({
            'error': '页面不存在',
            'message': '您访问的页面不存在'
        })
        response.status_code = 404
        return response
    return render_template('404.html'), 404

@app.errorhandler(500)
def internal_server_error(e):
    db.session.rollback()
    app.logger.error(f"500错误: {str(e)}", exc_info=True)
    flash('服务器内部错误，请稍后重试', 'error')
    return redirect(url_for('index'))

@app.teardown_request
def teardown_request(exception=None):
    if exception:
        db.session.rollback()
        app.logger.error(f"请求处理过程中发生异常: {str(exception)}")

if __name__ == '__main__':
    with app.app_context():
        init_database()
    
    app.run(debug=True, port=5000)
