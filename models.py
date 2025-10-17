from sqlalchemy import (create_engine, MetaData, Table, Column, Integer, String,
                        Float, DateTime, ForeignKey, insert)
from werkzeug.security import generate_password_hash
from datetime import datetime
DATABASE_URL = 'sqlite:///smart_parking.db'

engine = create_engine(DATABASE_URL)
metadata = MetaData()


users = Table('users', metadata,
    Column('id', Integer, primary_key=True, autoincrement=True),
    Column('name', String, nullable=False),
    Column('email', String, nullable=False, unique=True),
    Column('password_hash', String, nullable=False),
    Column('role', String, nullable=False, default='user'),
    Column('created_at', DateTime, default=datetime.utcnow)
)

parking_lots = Table('parking_lots', metadata,
    Column('id', Integer, primary_key=True, autoincrement=True),
    Column('name', String, nullable=False),
    Column('address', String, nullable=False),
    Column('pincode', String, nullable=False),
    Column('price', Float, nullable=False),
    Column('max_spots', Integer, nullable=False)
)

slots = Table('slots', metadata,
    Column('id', Integer, primary_key=True, autoincrement=True),
    Column('lot_id', Integer, ForeignKey('parking_lots.id', ondelete='CASCADE'), nullable=False),
    Column('slot_number', Integer, nullable=False),
    Column('status', String, nullable=False, default='A') # A: Available, O: Occupied, R: Reserved
)

bookings = Table('bookings', metadata,
    Column('id', Integer, primary_key=True, autoincrement=True),
    Column('user_id', Integer, ForeignKey('users.id'), nullable=False),
    Column('slot_id', Integer, ForeignKey('slots.id'), nullable=False),
    Column('status', String, nullable=False), # reserved, active, completed
    Column('reservation_timestamp', DateTime),
    Column('parking_timestamp', DateTime),
    Column('leaving_timestamp', DateTime),
    Column('final_cost', Float)
)


def init_db():

    metadata.create_all(engine)
    
    with engine.connect() as connection:
        with connection.begin():
            admin_check = users.select().where(users.c.role == 'admin')
            result = connection.execute(admin_check).fetchone()
            
            if result is None:
                admin_insert_stmt = insert(users).values(
                    name='Admin User',
                    email='admin@app.com',
                    password_hash=generate_password_hash('password'),
                    role='admin'
                )
                connection.execute(admin_insert_stmt)
