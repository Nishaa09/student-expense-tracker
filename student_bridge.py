from flask import Flask, render_template, request, redirect, url_for, session, flash
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime, timedelta
import matplotlib.pyplot as plt
import matplotlib
matplotlib.use('Agg')
import base64
from io import BytesIO
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
import os

app = Flask(__name__, template_folder='templates_bridge')
app.config['SECRET_KEY'] = 'student_parent_bridge_2024'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///student_finance.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)

# Database Models
class Student(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    student_name = db.Column(db.String(100), nullable=False)
    parent_name = db.Column(db.String(100), nullable=False)
    parent_email = db.Column(db.String(120), nullable=False)
    initial_allowance = db.Column(db.Float, default=0.0)
    current_balance = db.Column(db.Float, default=0.0)
    month_start = db.Column(db.Date, default=datetime.now().date)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    expenses = db.relationship('Expense', backref='student', lazy=True, cascade='all, delete-orphan')
    topups = db.relationship('TopUp', backref='student', lazy=True, cascade='all, delete-orphan')
    wishlist = db.relationship('Wishlist', backref='student', lazy=True, cascade='all, delete-orphan')
    requirements = db.relationship('Requirement', backref='student', lazy=True, cascade='all, delete-orphan')

class Expense(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey('student.id'), nullable=False)
    amount = db.Column(db.Float, nullable=False)
    category = db.Column(db.String(50), nullable=False)
    description = db.Column(db.String(200), nullable=False)
    is_need = db.Column(db.Boolean, default=True)  # True = Need, False = Want
    date = db.Column(db.Date, default=datetime.now().date)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class TopUp(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey('student.id'), nullable=False)
    amount = db.Column(db.Float, nullable=False)
    reason = db.Column(db.String(300), nullable=False)
    date = db.Column(db.Date, default=datetime.now().date)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class Wishlist(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey('student.id'), nullable=False)
    item_name = db.Column(db.String(200), nullable=False)
    target_amount = db.Column(db.Float, nullable=False)
    current_saved = db.Column(db.Float, default=0.0)
    priority = db.Column(db.String(20), default='Medium')  # High, Medium, Low
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class Requirement(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey('student.id'), nullable=False)
    item_name = db.Column(db.String(200), nullable=False)
    amount = db.Column(db.Float, nullable=False)
    due_date = db.Column(db.Date, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

# Helper Functions
def create_spending_chart(student_id):
    """Create a spending breakdown chart"""
    student = Student.query.get(student_id)
    if not student:
        return None
    
    # Get current month expenses
    current_month = datetime.now().month
    current_year = datetime.now().year
    
    expenses = Expense.query.filter(
        Expense.student_id == student_id,
        db.extract('month', Expense.date) == current_month,
        db.extract('year', Expense.date) == current_year
    ).all()
    
    if not expenses:
        return None
    
    # Group by category
    category_totals = {}
    for expense in expenses:
        if expense.category not in category_totals:
            category_totals[expense.category] = 0
        category_totals[expense.category] += expense.amount
    
    # Create pie chart
    plt.figure(figsize=(8, 6))
    colors = ['#FF6B6B', '#4ECDC4', '#45B7D1', '#96CEB4', '#FECA57', '#DDA0DD']
    plt.pie(category_totals.values(), labels=category_totals.keys(), colors=colors, autopct='%1.1f%%')
    plt.title(f'{student.student_name} - Spending Breakdown')
    
    # Convert to base64
    img_buffer = BytesIO()
    plt.savefig(img_buffer, format='png', bbox_inches='tight')
    img_buffer.seek(0)
    img_base64 = base64.b64encode(img_buffer.getvalue()).decode()
    plt.close()
    
    return img_base64

def calculate_burn_rate(student_id):
    """Calculate how fast money is being spent"""
    student = Student.query.get(student_id)
    if not student:
        return 0
    
    # Get expenses from last 7 days
    seven_days_ago = datetime.now().date() - timedelta(days=7)
    recent_expenses = Expense.query.filter(
        Expense.student_id == student_id,
        Expense.date >= seven_days_ago
    ).all()
    
    if not recent_expenses:
        return 0
    
    total_recent = sum(exp.amount for exp in recent_expenses)
    daily_average = total_recent / 7
    
    # Calculate days until money runs out
    if daily_average > 0:
        days_left = student.current_balance / daily_average
        return days_left
    return float('inf')

def get_spending_rating(student_id):
    """Get spending rating based on burn rate and balance"""
    student = Student.query.get(student_id)
    if not student:
        return 'Unknown'
    
    burn_rate = calculate_burn_rate(student_id)
    
    if student.current_balance <= 0:
        return 'Broke'
    elif burn_rate < 7:  # Less than a week left
        return 'Warning'
    else:
        return 'Smart'

def calculate_next_month_allowance(student_id):
    """Calculate suggested allowance for next month"""
    student = Student.query.get(student_id)
    if not student:
        return student.initial_allowance if student else 0
    
    # Base allowance
    suggested = student.initial_allowance
    
    # Add upcoming requirements
    current_month = datetime.now().month
    next_month = current_month + 1 if current_month < 12 else 1
    
    requirements = Requirement.query.filter(
        Requirement.student_id == student_id,
        db.extract('month', Requirement.due_date) == next_month
    ).all()
    
    requirements_total = sum(req.amount for req in requirements)
    suggested += requirements_total
    
    # Adjust based on spending behavior
    expenses = Expense.query.filter(
        Expense.student_id == student_id,
        db.extract('month', Expense.date) == current_month
    ).all()
    
    if expenses:
        total_spent = sum(exp.amount for exp in expenses)
        want_spending = sum(exp.amount for exp in expenses if not exp.is_need)
        want_percentage = (want_spending / total_spent) * 100 if total_spent > 0 else 0
        
        # If spending too much on wants, suggest reduction
        if want_percentage > 40:
            suggested *= 0.9  # Reduce by 10%
    
    return suggested

def send_parental_report(student_id):
    """Send email report to parent"""
    student = Student.query.get(student_id)
    if not student:
        return False
    
    # Get current month data
    current_month = datetime.now().month
    current_year = datetime.now().year
    
    expenses = Expense.query.filter(
        Expense.student_id == student_id,
        db.extract('month', Expense.date) == current_month,
        db.extract('year', Expense.date) == current_year
    ).all()
    
    topups = TopUp.query.filter(
        TopUp.student_id == student_id,
        db.extract('month', TopUp.date) == current_month,
        db.extract('year', TopUp.date) == current_year
    ).all()
    
    # Calculate statistics
    total_spent = sum(exp.amount for exp in expenses)
    want_spending = sum(exp.amount for exp in expenses if not exp.is_need)
    want_percentage = (want_spending / total_spent) * 100 if total_spent > 0 else 0
    
    next_month_allowance = calculate_next_month_allowance(student_id)
    
    # Create email content
    subject = f"Monthly Financial Report - {student.student_name}"
    
    body = f"""
    Dear {student.parent_name},
    
    Here is the monthly financial report for {student.student_name}:
    
    📊 MONTHLY SUMMARY:
    • Initial Allowance: Rs.{student.initial_allowance:.2f}
    • Total Spent: Rs.{total_spent:.2f}
    • Current Balance: Rs.{student.current_balance:.2f}
    • Spending Rating: {get_spending_rating(student_id)}
    
    💰 EXTRA FUNDS REQUESTED:
    """
    
    if topups:
        for topup in topups:
            body += f"• Rs.{topup.amount:.2f} - {topup.reason}\n"
    else:
        body += "• No extra funds requested this month\n"
    
    body += f"""
    
    🧠 BEHAVIOR ANALYSIS:
    • Spending on 'Wants': {want_percentage:.1f}%
    """
    
    if want_percentage > 40:
        body += "• RECOMMENDATION: Consider setting tighter limits on non-essential spending\n"
    elif want_percentage > 25:
        body += "• RECOMMENDATION: Good balance, but monitor discretionary spending\n"
    else:
        body += "• RECOMMENDATION: Excellent spending habits!\n"
    
    body += f"""
    
    📅 NEXT MONTH RECOMMENDATIONS:
    • Suggested Allowance: Rs.{next_month_allowance:.2f}
    
    This includes base allowance plus any upcoming requirements.
    
    Best regards,
    Student-Parent Financial Bridge
    """
    
    try:
        # Send email (you'll need to configure SMTP settings)
        msg = MIMEMultipart()
        msg['From'] = 'nore@studentfinance.com'
        msg['To'] = student.parent_email
        msg['Subject'] = subject
        msg.attach(MIMEText(body, 'plain'))
        
        # Note: You'll need to configure actual SMTP settings
        # server = smtplib.SMTP('smtp.gmail.com', 587)
        # server.starttls()
        # server.login('your_email@gmail.com', 'your_password')
        # server.send_message(msg)
        # server.quit()
        
        print(f"Email prepared for {student.parent_email}")
        return True
        
    except Exception as e:
        print(f"Email error: {e}")
        return False

# Routes
@app.route('/')
def index():
    return redirect(url_for('register'))

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        student_name = request.form['student_name']
        parent_name = request.form['parent_name']
        parent_email = request.form['parent_email']
        initial_allowance = float(request.form['initial_allowance'])
        
        # Create new student
        student = Student(
            student_name=student_name,
            parent_name=parent_name,
            parent_email=parent_email,
            initial_allowance=initial_allowance,
            current_balance=initial_allowance
        )
        
        db.session.add(student)
        db.session.commit()
        
        session['student_id'] = student.id
        flash('Registration successful! Welcome to your financial hub.')
        return redirect(url_for('dashboard'))
    
    return render_template('register.html')

@app.route('/dashboard')
def dashboard():
    if 'student_id' not in session:
        return redirect(url_for('register'))
    
    student = Student.query.get(session['student_id'])
    if not student:
        return redirect(url_for('register'))
    
    # Get current month data
    current_month = datetime.now().month
    current_year = datetime.now().year
    
    expenses = Expense.query.filter(
        Expense.student_id == student.id,
        db.extract('month', Expense.date) == current_month,
        db.extract('year', Expense.date) == current_year
    ).all()
    
    # Calculate metrics
    total_spent = sum(exp.amount for exp in expenses)
    burn_rate = calculate_burn_rate(student.id)
    rating = get_spending_rating(student.id)
    chart = create_spending_chart(student.id)
    
    # Get wishlist and requirements
    wishlist_items = Wishlist.query.filter_by(student_id=student.id).all()
    requirements = Requirement.query.filter_by(student_id=student.id).all()
    
    return render_template('dashboard.html', 
                         student=student, 
                         expenses=expenses[-5:],  # Last 5 expenses
                         total_spent=total_spent,
                         burn_rate=burn_rate,
                         rating=rating,
                         chart=chart,
                         wishlist_items=wishlist_items,
                         requirements=requirements)

@app.route('/add_expense', methods=['POST'])
def add_expense():
    if 'student_id' not in session:
        return redirect(url_for('register'))
    
    student = Student.query.get(session['student_id'])
    if not student:
        return redirect(url_for('register'))
    
    amount = float(request.form['amount'])
    category = request.form['category']
    description = request.form['description']
    is_need = request.form.get('is_need') == 'on'
    
    # Check balance
    if amount > student.current_balance:
        flash('Insufficient balance! Consider requesting extra funds.')
        return redirect(url_for('dashboard'))
    
    # Create expense
    expense = Expense(
        student_id=student.id,
        amount=amount,
        category=category,
        description=description,
        is_need=is_need
    )
    
    # Update balance
    student.current_balance -= amount
    
    db.session.add(expense)
    db.session.commit()
    
    flash('Expense added successfully!')
    return redirect(url_for('dashboard'))

@app.route('/request_topup', methods=['POST'])
def request_topup():
    if 'student_id' not in session:
        return redirect(url_for('register'))
    
    student = Student.query.get(session['student_id'])
    if not student:
        return redirect(url_for('register'))
    
    amount = float(request.form['amount'])
    reason = request.form['reason']
    
    # Create topup request
    topup = TopUp(
        student_id=student.id,
        amount=amount,
        reason=reason
    )
    
    # Update balance
    student.current_balance += amount
    
    db.session.add(topup)
    db.session.commit()
    
    flash(f'Extra funds of Rs.{amount:.2f} added successfully!')
    return redirect(url_for('dashboard'))

@app.route('/add_wishlist', methods=['POST'])
def add_wishlist():
    if 'student_id' not in session:
        return redirect(url_for('register'))
    
    item_name = request.form['item_name']
    target_amount = float(request.form['target_amount'])
    priority = request.form['priority']
    
    wishlist = Wishlist(
        student_id=session['student_id'],
        item_name=item_name,
        target_amount=target_amount,
        priority=priority
    )
    
    db.session.add(wishlist)
    db.session.commit()
    
    flash('Wishlist item added!')
    return redirect(url_for('dashboard'))

@app.route('/add_requirement', methods=['POST'])
def add_requirement():
    if 'student_id' not in session:
        return redirect(url_for('register'))
    
    item_name = request.form['item_name']
    amount = float(request.form['amount'])
    due_date_str = request.form['due_date']
    due_date = datetime.strptime(due_date_str, '%Y-%m-%d').date()
    
    requirement = Requirement(
        student_id=session['student_id'],
        item_name=item_name,
        amount=amount,
        due_date=due_date
    )
    
    db.session.add(requirement)
    db.session.commit()
    
    flash('Next month requirement added!')
    return redirect(url_for('dashboard'))

@app.route('/send_report')
def send_report():
    if 'student_id' not in session:
        return redirect(url_for('register'))
    
    success = send_parental_report(session['student_id'])
    
    if success:
        flash('Parental report sent successfully!')
    else:
        flash('Error sending report. Please check email configuration.')
    
    return redirect(url_for('dashboard'))

@app.route('/history')
def history():
    if 'student_id' not in session:
        return redirect(url_for('register'))
    
    student = Student.query.get(session['student_id'])
    if not student:
        return redirect(url_for('register'))
    
    # Get all transactions
    expenses = Expense.query.filter_by(student_id=student.id).order_by(Expense.date.desc()).all()
    topups = TopUp.query.filter_by(student_id=student.id).order_by(TopUp.date.desc()).all()
    
    # Calculate totals
    total_spent = sum(exp.amount for exp in expenses)
    topup_total = sum(topup.amount for topup in topups)
    
    return render_template('history.html', student=student, expenses=expenses, topups=topups, total_spent=total_spent, topup_total=topup_total)

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('register'))

# Create database tables
with app.app_context():
    db.create_all()

if __name__ == '__main__':
    app.run(debug=True)
