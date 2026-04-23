from datetime import datetime
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash

db = SQLAlchemy()

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(128), nullable=False)
    phone = db.Column(db.String(20))
    member_level = db.Column(db.String(20), default='普通会员')
    member_discount = db.Column(db.Float, default=1.0)
    points = db.Column(db.Integer, default=0)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    orders = db.relationship('Order', backref='user', lazy=True)
    reviews = db.relationship('Review', backref='user', lazy=True)
    favorites = db.relationship('Favorite', backref='user', lazy=True)
    notifications = db.relationship('Notification', backref='user', lazy=True)
    user_coupons = db.relationship('UserCoupon', backref='user', lazy=True)
    
    def set_password(self, password):
        self.password_hash = generate_password_hash(password)
    
    def check_password(self, password):
        return check_password_hash(self.password_hash, password)
    
    def to_dict(self):
        return {
            'id': self.id,
            'username': self.username,
            'email': self.email,
            'phone': self.phone,
            'member_level': self.member_level,
            'member_discount': self.member_discount,
            'points': self.points,
            'created_at': self.created_at.strftime('%Y-%m-%d %H:%M:%S')
        }

class Event(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text, nullable=False)
    category = db.Column(db.String(50), nullable=False)
    image_url = db.Column(db.String(255))
    price = db.Column(db.Float, nullable=False)
    duration = db.Column(db.String(50))
    average_rating = db.Column(db.Float, default=0.0)
    review_count = db.Column(db.Integer, default=0)
    is_on_sale = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    shows = db.relationship('Show', backref='event', lazy=True, cascade='all, delete-orphan')
    reviews = db.relationship('Review', backref='event', lazy=True)
    favorites = db.relationship('Favorite', backref='event', lazy=True)
    
    def to_dict(self):
        return {
            'id': self.id,
            'title': self.title,
            'description': self.description,
            'category': self.category,
            'image_url': self.image_url,
            'price': self.price,
            'duration': self.duration,
            'created_at': self.created_at.strftime('%Y-%m-%d %H:%M:%S')
        }

class Show(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    event_id = db.Column(db.Integer, db.ForeignKey('event.id'), nullable=False)
    date = db.Column(db.Date, nullable=False)
    time = db.Column(db.Time, nullable=False)
    venue = db.Column(db.String(100), nullable=False)
    total_seats = db.Column(db.Integer, nullable=False, default=100)
    available_seats = db.Column(db.Integer, nullable=False, default=100)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    seats = db.relationship('Seat', backref='show', lazy=True, cascade='all, delete-orphan')
    orders = db.relationship('Order', backref='show', lazy=True)
    
    def to_dict(self):
        return {
            'id': self.id,
            'event_id': self.event_id,
            'event_title': self.event.title if self.event else '',
            'date': self.date.strftime('%Y-%m-%d'),
            'time': self.time.strftime('%H:%M'),
            'venue': self.venue,
            'total_seats': self.total_seats,
            'available_seats': self.available_seats,
            'created_at': self.created_at.strftime('%Y-%m-%d %H:%M:%S')
        }

class Seat(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    show_id = db.Column(db.Integer, db.ForeignKey('show.id'), nullable=False)
    row = db.Column(db.String(1), nullable=False)
    number = db.Column(db.Integer, nullable=False)
    is_available = db.Column(db.Boolean, default=True)
    price = db.Column(db.Float, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    order_items = db.relationship('OrderItem', backref='seat', lazy=True)
    
    def to_dict(self):
        return {
            'id': self.id,
            'show_id': self.show_id,
            'row': self.row,
            'number': self.number,
            'is_available': self.is_available,
            'price': self.price,
            'seat_label': f'{self.row}{self.number}'
        }

class Order(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    order_number = db.Column(db.String(20), unique=True, nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    show_id = db.Column(db.Integer, db.ForeignKey('show.id'), nullable=False)
    user_coupon_id = db.Column(db.Integer, db.ForeignKey('user_coupon.id'))
    original_price = db.Column(db.Float, nullable=False)
    coupon_discount = db.Column(db.Float, default=0)
    member_discount = db.Column(db.Float, default=0)
    total_price = db.Column(db.Float, nullable=False)
    points_earned = db.Column(db.Integer, default=0)
    status = db.Column(db.String(20), default='pending')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    order_items = db.relationship('OrderItem', backref='order', lazy=True, cascade='all, delete-orphan')
    review = db.relationship('Review', backref='order', uselist=False, lazy=True)
    user_coupon = db.relationship('UserCoupon', backref='order', uselist=False, lazy=True)
    
    def to_dict(self):
        return {
            'id': self.id,
            'order_number': self.order_number,
            'user_id': self.user_id,
            'username': self.user.username if self.user else '',
            'show_id': self.show_id,
            'event_title': self.show.event.title if self.show and self.show.event else '',
            'date': self.show.date.strftime('%Y-%m-%d') if self.show else '',
            'time': self.show.time.strftime('%H:%M') if self.show else '',
            'venue': self.show.venue if self.show else '',
            'original_price': self.original_price,
            'coupon_discount': self.coupon_discount,
            'member_discount': self.member_discount,
            'total_price': self.total_price,
            'points_earned': self.points_earned,
            'status': self.status,
            'has_review': self.review is not None,
            'created_at': self.created_at.strftime('%Y-%m-%d %H:%M:%S'),
            'seats': [item.seat.seat_label for item in self.order_items]
        }

class OrderItem(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    order_id = db.Column(db.Integer, db.ForeignKey('order.id'), nullable=False)
    seat_id = db.Column(db.Integer, db.ForeignKey('seat.id'), nullable=False)
    price = db.Column(db.Float, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def to_dict(self):
        return {
            'id': self.id,
            'order_id': self.order_id,
            'seat_id': self.seat_id,
            'seat_label': self.seat.seat_label if self.seat else '',
            'price': self.price
        }

class Review(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    event_id = db.Column(db.Integer, db.ForeignKey('event.id'), nullable=False)
    order_id = db.Column(db.Integer, db.ForeignKey('order.id'), nullable=False)
    rating = db.Column(db.Integer, nullable=False)
    content = db.Column(db.Text, nullable=False)
    is_anonymous = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def to_dict(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'username': self.user.username if self.user else '',
            'event_id': self.event_id,
            'order_id': self.order_id,
            'rating': self.rating,
            'content': self.content,
            'is_anonymous': self.is_anonymous,
            'created_at': self.created_at.strftime('%Y-%m-%d %H:%M:%S')
        }

class Favorite(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    event_id = db.Column(db.Integer, db.ForeignKey('event.id'), nullable=False)
    notify_on_sale = db.Column(db.Boolean, default=True)
    notify_on_available = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    __table_args__ = (db.UniqueConstraint('user_id', 'event_id'),)
    
    def to_dict(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'event_id': self.event_id,
            'notify_on_sale': self.notify_on_sale,
            'notify_on_available': self.notify_on_available,
            'created_at': self.created_at.strftime('%Y-%m-%d %H:%M:%S')
        }

class Coupon(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(50), unique=True, nullable=False)
    name = db.Column(db.String(100), nullable=False)
    coupon_type = db.Column(db.String(20), nullable=False)
    discount_value = db.Column(db.Float, nullable=False)
    min_amount = db.Column(db.Float, default=0)
    max_discount = db.Column(db.Float)
    total_quantity = db.Column(db.Integer, nullable=False)
    used_quantity = db.Column(db.Integer, default=0)
    per_user_limit = db.Column(db.Integer, default=1)
    start_date = db.Column(db.DateTime, nullable=False)
    end_date = db.Column(db.DateTime, nullable=False)
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    user_coupons = db.relationship('UserCoupon', backref='coupon', lazy=True)
    
    def to_dict(self):
        return {
            'id': self.id,
            'code': self.code,
            'name': self.name,
            'coupon_type': self.coupon_type,
            'discount_value': self.discount_value,
            'min_amount': self.min_amount,
            'max_discount': self.max_discount,
            'total_quantity': self.total_quantity,
            'used_quantity': self.used_quantity,
            'per_user_limit': self.per_user_limit,
            'start_date': self.start_date.strftime('%Y-%m-%d %H:%M:%S'),
            'end_date': self.end_date.strftime('%Y-%m-%d %H:%M:%S'),
            'is_active': self.is_active,
            'remaining_quantity': self.total_quantity - self.used_quantity
        }

class UserCoupon(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    coupon_id = db.Column(db.Integer, db.ForeignKey('coupon.id'), nullable=False)
    order_id = db.Column(db.Integer, db.ForeignKey('order.id'))
    status = db.Column(db.String(20), default='unused')
    obtained_at = db.Column(db.DateTime, default=datetime.utcnow)
    used_at = db.Column(db.DateTime)
    
    __table_args__ = (db.UniqueConstraint('user_id', 'coupon_id'),)
    
    def to_dict(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'coupon_id': self.coupon_id,
            'coupon_name': self.coupon.name if self.coupon else '',
            'order_id': self.order_id,
            'status': self.status,
            'obtained_at': self.obtained_at.strftime('%Y-%m-%d %H:%M:%S'),
            'used_at': self.used_at.strftime('%Y-%m-%d %H:%M:%S') if self.used_at else None
        }

class Notification(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    notification_type = db.Column(db.String(50), nullable=False)
    title = db.Column(db.String(200), nullable=False)
    content = db.Column(db.Text)
    related_event_id = db.Column(db.Integer, db.ForeignKey('event.id'))
    related_order_id = db.Column(db.Integer, db.ForeignKey('order.id'))
    is_read = db.Column(db.Boolean, default=False)
    sent_via_email = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    read_at = db.Column(db.DateTime)
    
    def to_dict(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'notification_type': self.notification_type,
            'title': self.title,
            'content': self.content,
            'related_event_id': self.related_event_id,
            'related_order_id': self.related_order_id,
            'is_read': self.is_read,
            'sent_via_email': self.sent_via_email,
            'created_at': self.created_at.strftime('%Y-%m-%d %H:%M:%S'),
            'read_at': self.read_at.strftime('%Y-%m-%d %H:%M:%S') if self.read_at else None
        }
