import os
from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime
from collections import Counter


basedir = os.path.abspath(os.path.dirname(__file__))

app = Flask(__name__)
app.secret_key = os.urandom(24)
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///' + os.path.join(basedir, 'smart_parking.db')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)

class User(db.Model):
    __tablename__ = 'users'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(100), unique=True, nullable=False)
    password = db.Column(db.String(128), nullable=False)
    address = db.Column(db.String(200), nullable=True)
    pincode = db.Column(db.String(10), nullable=True)
    role = db.Column(db.String(10), nullable=False, default='user')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class ParkingLot(db.Model):
    __tablename__ = 'parking_lots'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    address = db.Column(db.String(200), nullable=False)
    pincode = db.Column(db.String(10), nullable=False)
    price = db.Column(db.Float, nullable=False)
    max_spots = db.Column(db.Integer, nullable=False)
    slots = db.relationship('Slot', backref='parking_lot', lazy=True, cascade="all, delete-orphan")

class Slot(db.Model):
    __tablename__ = 'slots'
    id = db.Column(db.Integer, primary_key=True)
    lot_id = db.Column(db.Integer, db.ForeignKey('parking_lots.id'), nullable=False)
    slot_number = db.Column(db.Integer, nullable=False)
    status = db.Column(db.String(1), default='A', nullable=False)

class Booking(db.Model):
    __tablename__ = 'bookings'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    slot_id = db.Column(db.Integer, db.ForeignKey('slots.id'), nullable=False)
    vehicle_number = db.Column(db.String(20), nullable=True)
    status = db.Column(db.String(20), nullable=False)
    reservation_timestamp = db.Column(db.DateTime)
    parking_timestamp = db.Column(db.DateTime)
    leaving_timestamp = db.Column(db.DateTime)
    final_cost = db.Column(db.Float)
    user = db.relationship('User', backref='bookings')
    slot = db.relationship('Slot', backref='bookings')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']
        user = User.query.filter_by(email=email).first()

        if user and user.password == password:
            session['user_id'] = user.id
            session['email'] = user.email
            session['role'] = user.role
            return redirect(url_for('dashboard'))
        else:
            flash("Invalid email or password", "danger")
            
    return render_template('login.html')

@app.route('/register', methods=['POST'])
def register():
    name = request.form['name']
    email = request.form['email']
    password = request.form['password']
    address = request.form.get('address', '')
    pincode = request.form.get('pincode', '')
    
    if User.query.filter_by(email=email).first():
        flash("Email address already registered.", "danger")
        return redirect(url_for('login'))
    
    
    new_user = User(
        name=name,
        email=email,
        password=password,
        address=address,
        pincode=pincode
    )
    
    db.session.add(new_user)
    db.session.commit()
    
    flash("Registration successful! Please log in.", "success")
    return redirect(url_for('login'))

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))

@app.route('/')
def index():
    return redirect(url_for('dashboard'))



@app.route('/favicon.ico')
def favicon():
    from flask import Response
    return Response('', mimetype='image/x-icon')


@app.route('/dashboard')
def dashboard():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    if session['role'] == 'admin':
        all_lots = ParkingLot.query.order_by(ParkingLot.name).all()
        all_users = User.query.order_by(User.created_at.desc()).all()
 
        revenue_data = {}
        for lot in all_lots:
            lot_bookings = Booking.query.join(Slot).filter(Slot.lot_id == lot.id, Booking.final_cost != None).all()
            revenue = sum(b.final_cost or 0 for b in lot_bookings)
            revenue_data[lot.name] = revenue
        occupancy_data = {}
        for lot in all_lots:
            available = sum(1 for s in lot.slots if s.status == 'A')
            occupied = sum(1 for s in lot.slots if s.status == 'O')
            reserved = sum(1 for s in lot.slots if s.status == 'R')
            occupancy_data[lot.name] = {
                'available': available,
                'occupied': occupied,
                'reserved': reserved
            }
        total_revenue = sum(revenue_data.values())
        total_spots = sum(lot.max_spots for lot in all_lots)
        total_occupied = sum(data['occupied'] for data in occupancy_data.values())
        occupancy_rate = round((total_occupied / total_spots) * 100, 1) if total_spots > 0 else 0
        
        admin_stats = {
            'total_revenue': total_revenue,
            'total_spots': total_spots,
            'total_occupied': total_occupied,
            'total_users': len(all_users),
            'occupancy_rate': occupancy_rate
        }
        
        return render_template('dashboard.html', role='admin', lots=all_lots, users=all_users, 
                             lot_to_edit=None, revenue_data=revenue_data, occupancy_data=occupancy_data, 
                             admin_stats=admin_stats)
    else:
        user_lots = ParkingLot.query.all()
        active_booking = Booking.query.filter_by(user_id=session['user_id']).filter(Booking.status.in_(['reserved', 'active'])).first()
        user_bookings = Booking.query.filter_by(user_id=session['user_id']).order_by(Booking.reservation_timestamp.desc()).limit(10).all()
        
        user_lot_usage = {}
        for booking in Booking.query.filter_by(user_id=session['user_id']).all():
            if booking.slot and booking.slot.parking_lot:
                lot_name = booking.slot.parking_lot.name
                user_lot_usage[lot_name] = user_lot_usage.get(lot_name, 0) + 1
        
        total_bookings = len(user_bookings)
        completed_bookings = len([b for b in user_bookings if b.status == 'completed'])
        active_bookings = len([b for b in user_bookings if b.status == 'active'])
        reserved_bookings = len([b for b in user_bookings if b.status == 'reserved'])
        
        booking_status_data = {
            'completed': completed_bookings,
            'active': active_bookings,
            'reserved': reserved_bookings
        }
        total_spent = sum(b.final_cost or 0 for b in user_bookings if b.final_cost)
        favorite_lot = max(user_lot_usage.items(), key=lambda x: x[1])[0] if user_lot_usage else 'None'
        
        user_stats = {
            'total_bookings': total_bookings,
            'completed_bookings': completed_bookings,
            'total_spent': total_spent,
            'favorite_lot': favorite_lot
        }
        
        return render_template('dashboard.html', role='user', lots=user_lots, active_booking=active_booking, 
                             user_bookings=user_bookings, user_lot_usage=user_lot_usage, 
                             booking_status_data=booking_status_data, user_stats=user_stats)


@app.route('/admin/lots/add', methods=['POST'])
def add_lot():
    if session.get('role') != 'admin':
        return redirect(url_for('dashboard'))
    new_lot = ParkingLot(
        name=request.form['name'],
        address=request.form['address'],
        pincode=request.form['pincode'],
        price=float(request.form['price']),
        max_spots=int(request.form['max_spots'])
    )
    db.session.add(new_lot)
    db.session.commit()

    for i in range(1, new_lot.max_spots + 1):
        new_slot = Slot(lot_id=new_lot.id, slot_number=i)
        db.session.add(new_slot)
    
    db.session.commit() 
    flash("Parking lot added successfully!", "success")
    return redirect(url_for('dashboard'))

@app.route('/admin/lots/edit/<int:lot_id>', methods=['GET', 'POST'])
def edit_lot(lot_id):
    if session.get('role') != 'admin':
        return redirect(url_for('dashboard'))

    lot_to_edit = ParkingLot.query.get_or_404(lot_id)

    if request.method == 'POST':
        lot_to_edit.name = request.form['name']
        lot_to_edit.address = request.form['address']
        lot_to_edit.pincode = request.form['pincode']
        lot_to_edit.price = float(request.form['price'])
        
        new_max_spots = int(request.form['max_spots'])
        current_max_spots = lot_to_edit.max_spots
        lot_to_edit.max_spots = new_max_spots

        if new_max_spots > current_max_spots:
            for i in range(current_max_spots + 1, new_max_spots + 1):
                new_slot = Slot(lot_id=lot_to_edit.id, slot_number=i)
                db.session.add(new_slot)
        elif new_max_spots < current_max_spots:
            num_to_delete = current_max_spots - new_max_spots
            slots_to_delete = Slot.query.filter_by(lot_id=lot_id, status='A').order_by(Slot.slot_number.desc()).limit(num_to_delete).all()
            for s in slots_to_delete:
                db.session.delete(s)

        db.session.commit()
        flash("Parking lot updated successfully!", "success")
        return redirect(url_for('dashboard'))

    all_lots = ParkingLot.query.order_by(ParkingLot.name).all()
    all_users = User.query.order_by(User.created_at.desc()).all()
    return render_template('dashboard.html', role='admin', lots=all_lots, users=all_users, lot_to_edit=lot_to_edit)


@app.route('/admin/lots/delete/<int:lot_id>', methods=['POST'])
def delete_lot(lot_id):
    if session.get('role') != 'admin':
        return redirect(url_for('dashboard'))
    
    lot_to_delete = ParkingLot.query.get_or_404(lot_id)
    
    occupied_spots = Slot.query.filter_by(lot_id=lot_id).filter(Slot.status != 'A').first()
    if occupied_spots:
        flash("Cannot delete lot with occupied/reserved spots.", "danger")
    else:
        db.session.delete(lot_to_delete)
        db.session.commit()
        flash("Parking lot deleted successfully.", "success")
        
    return redirect(url_for('dashboard'))

@app.route('/admin/lots/inspect/<int:lot_id>')
def inspect_lot(lot_id):
    if session.get('role') != 'admin':
        return redirect(url_for('dashboard'))

    lot = ParkingLot.query.get_or_404(lot_id)

    all_spots = Slot.query.filter_by(lot_id=lot.id).order_by(Slot.slot_number).all()

    return render_template('inspect_lot.html', lot=lot, spots=all_spots)

@app.route('/admin/lots/data/<int:lot_id>')
def get_lot_data(lot_id):
    if session.get('role') != 'admin':
        return {'error': 'Unauthorized'}, 403
    lot = ParkingLot.query.get_or_404(lot_id)
    return {
        'name': lot.name,
        'address': lot.address,
        'pincode': lot.pincode,
        'price': lot.price,
        'max_spots': lot.max_spots
    }

@app.route('/admin/slot/<int:slot_id>/users')
def get_slot_users(slot_id):
    if session.get('role') != 'admin':
        return {'error': 'Unauthorized'}, 403
    from sqlalchemy.orm import joinedload
    slot = Slot.query.options(joinedload(Slot.bookings).joinedload(Booking.user)).get_or_404(slot_id)
    bookings = Booking.query.filter_by(slot_id=slot_id).filter(Booking.status.in_(['active', 'completed'])).order_by(Booking.parking_timestamp.desc()).all()
    users = []
    for b in bookings:
        users.append({
            'user_id': b.user.id,
            'name': b.user.name,
            'email': b.user.email,
            'vehicle_number': b.vehicle_number,
            'status': b.status,
            'parking_time': b.parking_timestamp.strftime('%Y-%m-%d %H:%M') if b.parking_timestamp else None,
            'leaving_time': b.leaving_timestamp.strftime('%Y-%m-%d %H:%M') if b.leaving_timestamp else None
        })
    return {'users': users, 'occupied': any(b.status == 'active' for b in bookings)}



@app.route('/user/reserve', methods=['POST'])
def reserve_spot():
    user_id = session.get('user_id')
    lot_id = request.form.get('lot_id')
    vehicle_number = request.form.get('vehicle_number', '')
    
    available_spot = Slot.query.filter_by(lot_id=lot_id, status='A').order_by(Slot.slot_number).first()
    
    if not available_spot:
        flash("No spots available in this lot.", "danger")
        return redirect(url_for('dashboard'))
    
    available_spot.status = 'R'
    
    new_booking = Booking(
        user_id=session['user_id'],
        slot_id=available_spot.id,
        vehicle_number=vehicle_number,
        status='reserved',
        reservation_timestamp=datetime.now()
    )
    db.session.add(new_booking)
    db.session.commit()
    
    flash(f"Spot P-{available_spot.slot_number} in {available_spot.parking_lot.name} has been reserved!", "success")
    return redirect(url_for('dashboard'))

@app.route('/user/park', methods=['POST'])
def park_vehicle():
    booking_id = request.form['booking_id']
    
    booking = Booking.query.get_or_404(booking_id)
    booking.status = 'active'
    booking.parking_timestamp = datetime.now()
    booking.slot.status = 'O'
    
    db.session.commit()
    flash("Vehicle parked successfully.", "success")
    return redirect(url_for('dashboard'))

@app.route('/user/booking/<int:booking_id>')
def get_booking_details(booking_id):
    booking = Booking.query.get_or_404(booking_id)
    
    if booking.user_id != session.get('user_id'):
        return {'error': 'Unauthorized'}, 403
    
  
    estimated_cost = 0
    if booking.status == 'active' and booking.parking_timestamp:
        parking_time = booking.parking_timestamp
        leaving_time = datetime.now()
        duration_hours = (leaving_time - parking_time).total_seconds() / 3600
        estimated_cost = duration_hours * booking.slot.parking_lot.price
    else:
        estimated_cost = 0
    return {
        'slot_id': booking.slot_id,
        'vehicle_number': booking.vehicle_number,
        'parking_time': booking.parking_timestamp.strftime('%Y-%m-%d %H:%M') if booking.parking_timestamp else 'N/A',
        'releasing_time': datetime.now().strftime('%Y-%m-%d %H:%M'),
        'total_cost': f"₹{estimated_cost:.2f}" if estimated_cost > 0 else 'N/A'
    }

@app.route('/user/release', methods=['POST'])
def release_vehicle():
    booking_id = request.form['booking_id']
    booking = Booking.query.get_or_404(booking_id)
    
    parking_time = booking.parking_timestamp
    leaving_time = datetime.now()
    duration_hours = (leaving_time - parking_time).total_seconds() / 3600
    final_cost = duration_hours * booking.slot.parking_lot.price
    flash(f"Spot released. You parked for {duration_hours:.2f} hour(s). Total cost: ₹{final_cost:.2f}", "info")

    booking.status = 'completed'
    booking.leaving_timestamp = leaving_time
    booking.final_cost = final_cost
    booking.slot.status = 'A'
    
    db.session.commit()
    return redirect(url_for('dashboard'))

@app.route('/user/next-available-spot/<int:lot_id>')
def get_next_available_spot(lot_id):
    if 'user_id' not in session:
        return {'error': 'Unauthorized'}, 403
    user_id = session['user_id']
    user = User.query.get(user_id)
    spot = Slot.query.filter_by(lot_id=lot_id, status='A').order_by(Slot.slot_number).first()
    if not spot:
        return {'error': 'No available spot'}, 404
    return {
        'spot_id': spot.slot_number,  
        'lot_id': lot_id,
        'user_id': user_id,
        'username': user.name
    }

# @app.route('/user/delete',methods=['POST'])
# def delete_account():
#     if 'user_id' not in session:
#         flash("You must be logged in to delete your account")
#         return redirect(url_for('login'))
    
#     user_id=session['user_id']
#     user=User.query.get(user_id)

#     db.session.delete(user)
#     db.session.commit()
#     db.session.clear()
#     return redirect (url_for('dashboard'))


if __name__ == '__main__':
    app.run(debug=True)

