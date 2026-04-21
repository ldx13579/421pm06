from flask import render_template, redirect, url_for, flash, request
from flask_login import login_required, current_user
from functools import wraps
from app.admin import admin
from app import db
from app.models import Performance, Showtime, Seat, Order, User
from datetime import datetime, timedelta
from sqlalchemy import func

def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated or not current_user.is_admin:
            flash('请先以管理员身份登录。', 'error')
            return redirect(url_for('auth.admin_login'))
        return f(*args, **kwargs)
    return decorated_function

@admin.route('/dashboard')
@login_required
@admin_required
def dashboard():
    total_performances = Performance.query.count()
    total_orders = Order.query.count()
    total_users = User.query.filter_by(is_admin=False).count()
    total_revenue = db.session.query(func.sum(Order.total_price)).scalar() or 0
    
    recent_orders = Order.query.order_by(Order.created_at.desc()).limit(5).all()
    
    return render_template('admin/dashboard.html',
                          total_performances=total_performances,
                          total_orders=total_orders,
                          total_users=total_users,
                          total_revenue=total_revenue,
                          recent_orders=recent_orders)

@admin.route('/performances')
@login_required
@admin_required
def manage_performances():
    performances = Performance.query.order_by(Performance.created_at.desc()).all()
    return render_template('admin/performances.html', performances=performances)

@admin.route('/performance/add', methods=['GET', 'POST'])
@login_required
@admin_required
def add_performance():
    if request.method == 'POST':
        title = request.form.get('title')
        description = request.form.get('description')
        category = request.form.get('category')
        price = float(request.form.get('price'))
        image = request.form.get('image') or 'default.jpg'
        
        performance = Performance(
            title=title,
            description=description,
            category=category,
            price=price,
            image=image
        )
        
        db.session.add(performance)
        db.session.commit()
        
        flash('演出添加成功！', 'success')
        return redirect(url_for('admin.manage_performances'))
    
    return render_template('admin/add_performance.html')

@admin.route('/performance/<int:performance_id>/edit', methods=['GET', 'POST'])
@login_required
@admin_required
def edit_performance(performance_id):
    performance = Performance.query.get_or_404(performance_id)
    
    if request.method == 'POST':
        performance.title = request.form.get('title')
        performance.description = request.form.get('description')
        performance.category = request.form.get('category')
        performance.price = float(request.form.get('price'))
        performance.image = request.form.get('image') or 'default.jpg'
        
        db.session.commit()
        flash('演出信息更新成功！', 'success')
        return redirect(url_for('admin.manage_performances'))
    
    return render_template('admin/edit_performance.html', performance=performance)

@admin.route('/performance/<int:performance_id>/delete', methods=['POST'])
@login_required
@admin_required
def delete_performance(performance_id):
    performance = Performance.query.get_or_404(performance_id)
    db.session.delete(performance)
    db.session.commit()
    flash('演出已删除！', 'success')
    return redirect(url_for('admin.manage_performances'))

@admin.route('/showtimes/<int:performance_id>')
@login_required
@admin_required
def manage_showtimes(performance_id):
    performance = Performance.query.get_or_404(performance_id)
    showtimes = Showtime.query.filter_by(performance_id=performance_id).order_by(Showtime.date_time).all()
    return render_template('admin/showtimes.html', performance=performance, showtimes=showtimes)

@admin.route('/showtime/add/<int:performance_id>', methods=['GET', 'POST'])
@login_required
@admin_required
def add_showtime(performance_id):
    performance = Performance.query.get_or_404(performance_id)
    
    if request.method == 'POST':
        date_time_str = request.form.get('date_time')
        venue = request.form.get('venue')
        total_seats = int(request.form.get('total_seats'))
        
        date_time = datetime.strptime(date_time_str, '%Y-%m-%dT%H:%M')
        
        showtime = Showtime(
            performance_id=performance_id,
            date_time=date_time,
            venue=venue,
            total_seats=total_seats,
            available_seats=total_seats
        )
        
        db.session.add(showtime)
        db.session.commit()
        
        rows = 5
        seats_per_row = 10
        for row in range(1, rows + 1):
            row_letter = chr(64 + row)
            for seat_num in range(1, seats_per_row + 1):
                seat = Seat(
                    showtime_id=showtime.id,
                    seat_number=f'{row_letter}{seat_num}',
                    is_available=True
                )
                db.session.add(seat)
        
        db.session.commit()
        
        flash('场次添加成功！', 'success')
        return redirect(url_for('admin.manage_showtimes', performance_id=performance_id))
    
    return render_template('admin/add_showtime.html', performance=performance)

@admin.route('/showtime/<int:showtime_id>/edit', methods=['GET', 'POST'])
@login_required
@admin_required
def edit_showtime(showtime_id):
    showtime = Showtime.query.get_or_404(showtime_id)
    performance = showtime.performance
    
    if request.method == 'POST':
        date_time_str = request.form.get('date_time')
        showtime.date_time = datetime.strptime(date_time_str, '%Y-%m-%dT%H:%M')
        showtime.venue = request.form.get('venue')
        
        db.session.commit()
        flash('场次信息更新成功！', 'success')
        return redirect(url_for('admin.manage_showtimes', performance_id=performance.id))
    
    return render_template('admin/edit_showtime.html', showtime=showtime, performance=performance)

@admin.route('/showtime/<int:showtime_id>/delete', methods=['POST'])
@login_required
@admin_required
def delete_showtime(showtime_id):
    showtime = Showtime.query.get_or_404(showtime_id)
    performance_id = showtime.performance_id
    db.session.delete(showtime)
    db.session.commit()
    flash('场次已删除！', 'success')
    return redirect(url_for('admin.manage_showtimes', performance_id=performance_id))

@admin.route('/seats/<int:showtime_id>')
@login_required
@admin_required
def manage_seats(showtime_id):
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
    
    return render_template('admin/seats.html', showtime=showtime, rows=rows)

@admin.route('/orders')
@login_required
@admin_required
def view_orders():
    orders = Order.query.order_by(Order.created_at.desc()).all()
    return render_template('admin/orders.html', orders=orders)

@admin.route('/statistics')
@login_required
@admin_required
def statistics():
    total_orders = Order.query.count()
    total_revenue = db.session.query(func.sum(Order.total_price)).scalar() or 0
    total_users = User.query.filter_by(is_admin=False).count()
    total_performances = Performance.query.count()
    
    performances = Performance.query.all()
    performance_stats = []
    for p in performances:
        orders_count = Order.query.join(Showtime).filter(Showtime.performance_id == p.id).count()
        revenue = db.session.query(func.sum(Order.total_price)).join(Showtime).filter(Showtime.performance_id == p.id).scalar() or 0
        performance_stats.append({
            'performance': p,
            'orders_count': orders_count,
            'revenue': revenue
        })
    
    return render_template('admin/statistics.html',
                          total_orders=total_orders,
                          total_revenue=total_revenue,
                          total_users=total_users,
                          total_performances=total_performances,
                          performance_stats=performance_stats)
