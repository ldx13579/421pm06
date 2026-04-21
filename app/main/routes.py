from flask import render_template, redirect, url_for, flash, request, session
from flask_login import login_required, current_user
from app.main import main
from app import db
from app.models import Performance, Showtime, Seat, Order, User
from datetime import datetime, timedelta

@main.route('/')
def index():
    performances = Performance.query.order_by(Performance.created_at.desc()).limit(6).all()
    return render_template('index.html', performances=performances)

@main.route('/performances')
def performances():
    category = request.args.get('category', '')
    if category:
        performances = Performance.query.filter_by(category=category).all()
    else:
        performances = Performance.query.all()
    categories = db.session.query(Performance.category).distinct().all()
    categories = [c[0] for c in categories]
    return render_template('performances.html', performances=performances, 
                          categories=categories, current_category=category)

@main.route('/performance/<int:performance_id>')
def performance_detail(performance_id):
    performance = Performance.query.get_or_404(performance_id)
    showtimes = Showtime.query.filter_by(performance_id=performance_id).order_by(Showtime.date_time).all()
    return render_template('performance_detail.html', performance=performance, showtimes=showtimes)

@main.route('/showtime/<int:showtime_id>')
@login_required
def select_seats(showtime_id):
    showtime = Showtime.query.get_or_404(showtime_id)
    seats = Seat.query.filter_by(showtime_id=showtime_id).all()
    
    rows = {}
    for seat in seats:
        row = seat.seat_number[0]
        if row not in rows:
            rows[row] = []
        rows[row].append(seat)
    
    for row in rows:
        rows[row].sort(key=lambda x: int(x.seat_number[1:]))
    
    return render_template('select_seats.html', showtime=showtime, rows=rows)

@main.route('/book', methods=['POST'])
@login_required
def book_tickets():
    showtime_id = request.form.get('showtime_id')
    selected_seats = request.form.getlist('seats')
    
    if not selected_seats:
        flash('请至少选择一个座位。', 'error')
        return redirect(url_for('main.select_seats', showtime_id=showtime_id))
    
    showtime = Showtime.query.get_or_404(showtime_id)
    total_price = len(selected_seats) * showtime.performance.price
    
    session['booking_info'] = {
        'showtime_id': showtime_id,
        'seats': selected_seats,
        'total_price': total_price
    }
    
    return render_template('confirm_booking.html', 
                          showtime=showtime, 
                          seats=selected_seats, 
                          total_price=total_price)

@main.route('/confirm_booking', methods=['POST'])
@login_required
def confirm_booking():
    booking_info = session.get('booking_info')
    if not booking_info:
        flash('预订信息已过期，请重新选择。', 'error')
        return redirect(url_for('main.index'))
    
    showtime_id = booking_info['showtime_id']
    seats = booking_info['seats']
    total_price = booking_info['total_price']
    
    showtime = Showtime.query.get_or_404(showtime_id)
    
    for seat_num in seats:
        seat = Seat.query.filter_by(showtime_id=showtime_id, seat_number=seat_num).first()
        if seat and seat.is_available:
            seat.is_available = False
        else:
            flash(f'座位 {seat_num} 已被占用，请重新选择。', 'error')
            return redirect(url_for('main.select_seats', showtime_id=showtime_id))
    
    showtime.available_seats -= len(seats)
    
    order = Order(
        user_id=current_user.id,
        showtime_id=showtime_id,
        seats=','.join(seats),
        total_price=total_price,
        status='已支付'
    )
    
    db.session.add(order)
    db.session.commit()
    
    session.pop('booking_info', None)
    
    flash('购票成功！您可以在订单中心查看详情。', 'success')
    return redirect(url_for('main.my_orders'))

@main.route('/my_orders')
@login_required
def my_orders():
    orders = Order.query.filter_by(user_id=current_user.id).order_by(Order.created_at.desc()).all()
    return render_template('my_orders.html', orders=orders)

@main.route('/profile', methods=['GET', 'POST'])
@login_required
def profile():
    if request.method == 'POST':
        username = request.form.get('username')
        email = request.form.get('email')
        phone = request.form.get('phone')
        password = request.form.get('password')
        
        existing_user = User.query.filter(
            User.id != current_user.id,
            (User.username == username) | (User.email == email)
        ).first()
        
        if existing_user:
            if existing_user.username == username:
                flash('用户名已被使用。', 'error')
            else:
                flash('邮箱已被使用。', 'error')
            return redirect(url_for('main.profile'))
        
        current_user.username = username
        current_user.email = email
        current_user.phone = phone
        
        if password:
            current_user.set_password(password)
        
        db.session.commit()
        flash('个人信息更新成功！', 'success')
        return redirect(url_for('main.profile'))
    
    return render_template('profile.html')
