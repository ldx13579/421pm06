from flask import Flask, render_template, request, redirect, url_for, flash, session, jsonify
from datetime import datetime, date, time
import random
import string

from config import Config
from models import db, User, Event, Show, Seat, Order, OrderItem

app = Flask(__name__)
app.config.from_object(Config)
db.init_app(app)

def generate_order_number():
    timestamp = datetime.now().strftime('%Y%m%d%H%M%S')
    random_str = ''.join(random.choices(string.ascii_uppercase + string.digits, k=6))
    return f'TK{timestamp}{random_str}'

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
    return render_template('event_detail.html', event=event, shows=shows)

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
    
    return render_template('show_detail.html', show=show, event=event, 
                          seats_by_row=seats_by_row, sorted_rows=sorted_rows)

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
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')
        
        if not all([username, password]):
            flash('请填写用户名和密码', 'error')
            return redirect(url_for('login'))
        
        user = User.query.filter_by(username=username).first()
        
        if user and user.check_password(password):
            session['user_id'] = user.id
            session['username'] = user.username
            session['is_admin'] = False
            flash('登录成功', 'success')
            return redirect(url_for('index'))
        else:
            flash('用户名或密码错误', 'error')
            return redirect(url_for('login'))
    
    return render_template('login.html')

@app.route('/admin/login', methods=['GET', 'POST'])
def admin_login():
    if 'is_admin' in session and session['is_admin']:
        return redirect(url_for('admin_dashboard'))
    
    if request.method == 'POST':
        password = request.form.get('password', '')
        
        if password == app.config['ADMIN_PASSWORD']:
            session['is_admin'] = True
            flash('管理员登录成功', 'success')
            return redirect(url_for('admin_dashboard'))
        else:
            flash('管理员密码错误', 'error')
            return redirect(url_for('admin_login'))
    
    return render_template('admin_login.html')

@app.route('/logout')
def logout():
    session.clear()
    flash('已退出登录', 'success')
    return redirect(url_for('index'))

@app.route('/profile', methods=['GET', 'POST'])
def profile():
    if 'user_id' not in session:
        flash('请先登录', 'error')
        return redirect(url_for('login'))
    
    user = User.query.get_or_404(session['user_id'])
    
    if request.method == 'POST':
        email = request.form.get('email', '').strip()
        phone = request.form.get('phone', '').strip()
        current_password = request.form.get('current_password', '')
        new_password = request.form.get('new_password', '')
        confirm_password = request.form.get('confirm_password', '')
        
        existing_user = User.query.filter_by(email=email).first()
        if existing_user and existing_user.id != user.id:
            flash('邮箱已被其他账户使用', 'error')
            return redirect(url_for('profile'))
        
        user.email = email
        user.phone = phone
        
        if new_password:
            if not current_password:
                flash('请输入当前密码', 'error')
                return redirect(url_for('profile'))
            
            if not user.check_password(current_password):
                flash('当前密码错误', 'error')
                return redirect(url_for('profile'))
            
            if new_password != confirm_password:
                flash('两次输入的新密码不一致', 'error')
                return redirect(url_for('profile'))
            
            user.set_password(new_password)
        
        db.session.commit()
        flash('个人信息更新成功', 'success')
        return redirect(url_for('profile'))
    
    return render_template('profile.html', user=user)

@app.route('/book', methods=['POST'])
def book_tickets():
    if 'user_id' not in session:
        flash('请先登录', 'error')
        return redirect(url_for('login'))
    
    show_id = request.form.get('show_id', type=int)
    selected_seats = request.form.getlist('seats')
    
    if not show_id or not selected_seats:
        flash('请选择座位', 'error')
        return redirect(url_for('show_detail', show_id=show_id))
    
    show = Show.query.get_or_404(show_id)
    
    seat_objects = []
    for seat_id in selected_seats:
        seat = Seat.query.get(int(seat_id))
        if seat and seat.is_available and seat.show_id == show_id:
            seat_objects.append(seat)
        else:
            flash(f'座位 {seat.seat_label if seat else seat_id} 不可用', 'error')
            return redirect(url_for('show_detail', show_id=show_id))
    
    total_price = sum(seat.price for seat in seat_objects)
    
    order = Order(
        order_number=generate_order_number(),
        user_id=session['user_id'],
        show_id=show_id,
        total_price=total_price,
        status='confirmed'
    )
    
    db.session.add(order)
    db.session.commit()
    
    for seat in seat_objects:
        seat.is_available = False
        
        order_item = OrderItem(
            order_id=order.id,
            seat_id=seat.id,
            price=seat.price
        )
        db.session.add(order_item)
    
    show.available_seats = show.available_seats - len(seat_objects)
    
    db.session.commit()
    
    flash(f'购票成功！订单号：{order.order_number}', 'success')
    return redirect(url_for('order_detail', order_id=order.id))

@app.route('/orders')
def orders():
    if 'user_id' not in session:
        flash('请先登录', 'error')
        return redirect(url_for('login'))
    
    orders = Order.query.filter_by(user_id=session['user_id']).order_by(Order.created_at.desc()).all()
    return render_template('orders.html', orders=orders)

@app.route('/order/<int:order_id>')
def order_detail(order_id):
    if 'user_id' not in session:
        flash('请先登录', 'error')
        return redirect(url_for('login'))
    
    order = Order.query.get_or_404(order_id)
    
    if order.user_id != session['user_id'] and not session.get('is_admin', False):
        flash('无权查看此订单', 'error')
        return redirect(url_for('orders'))
    
    return render_template('order_detail.html', order=order)

@app.route('/admin')
def admin_dashboard():
    if not session.get('is_admin', False):
        flash('请先以管理员身份登录', 'error')
        return redirect(url_for('admin_login'))
    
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
def admin_events():
    if not session.get('is_admin', False):
        flash('请先以管理员身份登录', 'error')
        return redirect(url_for('admin_login'))
    
    events = Event.query.order_by(Event.created_at.desc()).all()
    return render_template('admin/events.html', events=events)

@app.route('/admin/event/add', methods=['GET', 'POST'])
def admin_add_event():
    if not session.get('is_admin', False):
        flash('请先以管理员身份登录', 'error')
        return redirect(url_for('admin_login'))
    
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
def admin_edit_event(event_id):
    if not session.get('is_admin', False):
        flash('请先以管理员身份登录', 'error')
        return redirect(url_for('admin_login'))
    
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
def admin_delete_event(event_id):
    if not session.get('is_admin', False):
        flash('请先以管理员身份登录', 'error')
        return redirect(url_for('admin_login'))
    
    event = Event.query.get_or_404(event_id)
    
    db.session.delete(event)
    db.session.commit()
    
    flash('演出信息已删除', 'success')
    return redirect(url_for('admin_events'))

@app.route('/admin/shows')
def admin_shows():
    if not session.get('is_admin', False):
        flash('请先以管理员身份登录', 'error')
        return redirect(url_for('admin_login'))
    
    shows = Show.query.order_by(Show.date, Show.time).all()
    return render_template('admin/shows.html', shows=shows)

@app.route('/admin/show/add', methods=['GET', 'POST'])
def admin_add_show():
    if not session.get('is_admin', False):
        flash('请先以管理员身份登录', 'error')
        return redirect(url_for('admin_login'))
    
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
def admin_edit_show(show_id):
    if not session.get('is_admin', False):
        flash('请先以管理员身份登录', 'error')
        return redirect(url_for('admin_login'))
    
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
def admin_delete_show(show_id):
    if not session.get('is_admin', False):
        flash('请先以管理员身份登录', 'error')
        return redirect(url_for('admin_login'))
    
    show = Show.query.get_or_404(show_id)
    
    db.session.delete(show)
    db.session.commit()
    
    flash('场次已删除', 'success')
    return redirect(url_for('admin_shows'))

@app.route('/admin/orders')
def admin_orders():
    if not session.get('is_admin', False):
        flash('请先以管理员身份登录', 'error')
        return redirect(url_for('admin_login'))
    
    orders = Order.query.order_by(Order.created_at.desc()).all()
    return render_template('admin/orders.html', orders=orders)

@app.route('/admin/users')
def admin_users():
    if not session.get('is_admin', False):
        flash('请先以管理员身份登录', 'error')
        return redirect(url_for('admin_login'))
    
    users = User.query.order_by(User.created_at.desc()).all()
    return render_template('admin/users.html', users=users)

if __name__ == '__main__':
    with app.app_context():
        init_database()
    
    app.run(debug=True, port=5000)
