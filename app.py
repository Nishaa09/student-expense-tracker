"""
Smart Expense Tracker & Spending Advisor
A complete Flask web application for expense tracking and spending analysis
"""

import os
import hashlib
import calendar
from datetime import datetime, timedelta
from functools import wraps

from flask import Flask, render_template, request, redirect, url_for, session, flash
from flask_sqlalchemy import SQLAlchemy
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib
matplotlib.use('Agg')  # Use non-interactive backend

# Import dateutil for month calculations
try:
    from dateutil.relativedelta import relativedelta
except ImportError:
    # Fallback if dateutil is not available
    relativedelta = None

# Initialize Flask app
app = Flask(__name__)
app.config['SECRET_KEY'] = 'your-secret-key-here'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///student_finance.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

# Initialize SQLAlchemy
db = SQLAlchemy(app)

# Create static folder for graphs
if not os.path.exists('static'):
    os.makedirs('static')

# Database Models
class User(db.Model):
    """User model for authentication and profile data"""
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(120), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.now)
    expenses = db.relationship('Expense', backref='user', lazy=True, cascade='all, delete-orphan')

class Expense(db.Model):
    """Expense model for tracking individual expenses"""
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    amount = db.Column(db.Float, nullable=False)
    category = db.Column(db.String(50), nullable=False)
    date = db.Column(db.Date, nullable=False)
    description = db.Column(db.String(200), default='')

# Helper Functions
def hash_password(password):
    """Hash password using SHA-256"""
    return hashlib.sha256(password.encode()).hexdigest()

def verify_password(password, password_hash):
    """Verify password against hash"""
    return hash_password(password) == password_hash

def login_required(f):
    """Decorator to require login for routes"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

# Analysis Engine Functions
def get_monthly_analysis(user_id, year, month):
    """
    Analyze spending for a specific month using Pandas
    Returns dictionary with all analysis metrics including monthly comparisons
    """
    # Get user data
    user = User.query.get(user_id)
    if not user:
        return None
    
    # Get expenses for the month
    expenses = Expense.query.filter(
        Expense.user_id == user_id,
        db.extract('year', Expense.date) == year,
        db.extract('month', Expense.date) == month
    ).all()
    
    # Get previous month data for comparison
    if month == 1:
        prev_month = 12
        prev_year = year - 1
    else:
        prev_month = month - 1
        prev_year = year
    
    prev_expenses = Expense.query.filter(
        Expense.user_id == user_id,
        db.extract('year', Expense.date) == prev_year,
        db.extract('month', Expense.date) == prev_month
    ).all()
    
    # Analyze previous month categories
    prev_category_totals = {}
    if prev_expenses:
        prev_expenses_data = []
        for expense in prev_expenses:
            prev_expenses_data.append({
                'amount': expense.amount,
                'category': expense.category,
                'date': expense.date
            })
        prev_df = pd.DataFrame(prev_expenses_data)
        prev_category_totals = prev_df.groupby('category')['amount'].sum().to_dict()
    
    prev_total = sum(exp.amount for exp in prev_expenses) if prev_expenses else 0
    
    if not expenses:
        # Return empty analysis if no expenses
        return {
            'total_spent': 0,
            'category_totals': {},
            'category_percentages': {},
            'highest_category': None,
            'daily_spending': [],
            'expenses_df': pd.DataFrame(),
            'prev_month_total': prev_total,
            'month_over_month_change': 0,
            'spending_velocity': 'No Data'
        }
    
    # Convert to DataFrame for analysis
    expenses_data = []
    for expense in expenses:
        expenses_data.append({
            'amount': expense.amount,
            'category': expense.category,
            'date': expense.date
        })
    
    df = pd.DataFrame(expenses_data)
    
    # Total spending
    total_spent = df['amount'].sum()
    
    # Category analysis with comparison
    category_totals = df.groupby('category')['amount'].sum().to_dict()
    category_percentages = {}
    category_comparisons = {}  # Compare each category with previous month
    
    for category, amount in category_totals.items():
        category_percentages[category] = (amount / total_spent * 100) if total_spent > 0 else 0
        
        # Compare with previous month
        prev_amount = prev_category_totals.get(category, 0)
        if prev_amount > 0:
            change = ((amount - prev_amount) / prev_amount) * 100
            category_comparisons[category] = {
                'current_amount': amount,
                'previous_amount': prev_amount,
                'change_percent': change,
                'change_amount': amount - prev_amount
            }
        else:
            category_comparisons[category] = {
                'current_amount': amount,
                'previous_amount': 0,
                'change_percent': 0,
                'change_amount': amount
            }
    
    # Highest spending category
    highest_category = max(category_totals.items(), key=lambda x: x[1])[0] if category_totals else None
    
    # Daily spending trend
    daily_spending = df.groupby('date')['amount'].sum().reset_index()
    daily_spending['date'] = pd.to_datetime(daily_spending['date'])
    daily_spending = daily_spending.sort_values('date')
    
    # Month-over-month change
    month_over_month_change = ((total_spent - prev_total) / prev_total * 100) if prev_total > 0 else 0
    
    # Spending velocity analysis
    if len(daily_spending) > 1:
        mid_point = len(daily_spending) // 2
        first_half_avg = daily_spending.iloc[:mid_point]['amount'].mean()
        second_half_avg = daily_spending.iloc[mid_point:]['amount'].mean()
        velocity_ratio = second_half_avg / first_half_avg if first_half_avg > 0 else 1
        
        if velocity_ratio > 1.3:
            spending_velocity = 'Accelerating'
        elif velocity_ratio > 1.1:
            spending_velocity = 'Increasing'
        elif velocity_ratio < 0.7:
            spending_velocity = 'Decelerating'
        else:
            spending_velocity = 'Stable'
    else:
        spending_velocity = 'Insufficient Data'
    
    return {
        'total_spent': total_spent,
        'category_totals': category_totals,
        'category_percentages': category_percentages,
        'category_comparisons': category_comparisons,  # Detailed category comparisons
        'highest_category': highest_category,
        'daily_spending': daily_spending,
        'expenses_df': df,
        'prev_month_total': prev_total,
        'prev_category_totals': prev_category_totals,  # Previous month category totals
        'month_over_month_change': month_over_month_change,
        'spending_velocity': spending_velocity
    }

def calculate_spending_score(analysis_data, user):
    """
    Calculate spending score based on spending patterns
    Returns score (0-100) and rating
    """
    if not analysis_data or analysis_data['total_spent'] == 0:
        return 100, 'Smart'  # Perfect score for no spending
    
    score = 100  # Start with perfect score
    
    # Category concentration penalty
    if analysis_data['category_percentages']:
        max_category_percent = max(analysis_data['category_percentages'].values())
        if max_category_percent > 50:  # More than 50% in one category
            score -= 20
        elif max_category_percent > 30:  # More than 30% in one category
            score -= 10
    
    # Spending frequency analysis
    daily_spending = analysis_data.get('daily_spending')
    if daily_spending is not None and len(daily_spending) > 1:
        # Check for spending consistency
        amounts = [item['amount'] for item in daily_spending]
        avg_spending = sum(amounts) / len(amounts)
        high_spending_days = sum(1 for amount in amounts if amount > avg_spending * 1.5)
        
        if high_spending_days > len(amounts) * 0.3:  # More than 30% high-spending days
            score -= 15
    
    # Month-over-month change analysis
    month_change = analysis_data.get('month_over_month_change', 0)
    if month_change > 20:  # Spending increased by more than 20%
        score -= 25
    elif month_change > 10:  # Spending increased by more than 10%
        score -= 10
    
    # Ensure score is within bounds
    score = max(0, min(100, score))
    
    # Determine rating
    if score >= 80:
        rating = 'Smart'
    elif score >= 50:
        rating = 'Moderate'
    else:
        rating = 'Wasteful'
    
    return score, rating

def generate_suggestions(analysis_data, score, rating):
    """
    Generate emotionally intelligent spending suggestions based on analysis
    Returns list of smart, personalized suggestions with monthly insights
    """
    suggestions = []
    
    if not analysis_data or analysis_data['total_spent'] == 0:
        return ["🎯 Begin your financial journey by tracking expenses - awareness is the first step to wisdom."]
    
    # Monthly comparison insights
    prev_total = analysis_data.get('prev_month_total', 0)
    month_change = analysis_data.get('month_over_month_change', 0)
    velocity = analysis_data.get('spending_velocity', 'No Data')
    
    # Month-over-month analysis
    if prev_total > 0:
        if month_change > 20:
            suggestions.append(f"📈 Your spending increased by {month_change:.0f}% compared to last month ({['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'][(datetime.now().month - 2) % 12]}). This acceleration warrants strategic review.")
        elif month_change < -20:
            suggestions.append(f"📉 Excellent! Your spending decreased by {abs(month_change):.0f}% from last month. This discipline creates powerful financial momentum.")
        elif month_change > 0:
            suggestions.append(f"🔍 Spending is up {month_change:.0f}% from last month. Monitor this trend to ensure alignment with your financial intentions.")
    
    # Spending velocity insights
    if velocity == 'Accelerating':
        suggestions.append("⚡ Your spending velocity is accelerating - this pattern often precedes budget challenges. Consider implementing a mid-month financial checkpoint.")
    elif velocity == 'Decelerating':
        suggestions.append("🎯 Your spending velocity is decelerating - excellent financial discipline! This control creates opportunities for strategic investments.")
    elif velocity == 'Increasing':
        suggestions.append("📊 Spending momentum is building - a perfect time to pause and assess whether increased expenses align with your values.")
    
    # Overspending warning - empathetic and actionable
    if analysis_data['total_spent'] > analysis_data['allowed_budget']:
        overspend = analysis_data['total_spent'] - analysis_data['allowed_budget']
        overspend_percent = (overspend / analysis_data['allowed_budget']) * 100
        if overspend_percent > 20:
            suggestions.append(f"🔍 You've exceeded your budget by Rs {overspend:.2f} ({overspend_percent:.0f}%). This is a learning opportunity - let's identify patterns and create a strategic recovery plan.")
        else:
            suggestions.append(f"⚖️ Slightly over budget by Rs {overspend:.2f}. Small adjustments now prevent larger issues later. Consider reviewing recent discretionary spending.")
    
    # Dominant category suggestion - intelligent insights
    if analysis_data['highest_category']:
        highest_cat = analysis_data['highest_category']
        highest_percent = analysis_data['category_percentages'].get(highest_cat, 0)
        if highest_percent > 50:
            suggestions.append(f"🧠 {highest_cat} represents {highest_percent:.1f}% of your spending - this concentration suggests either a strategic investment or an area for optimization. Reflect on the value these expenses bring to your life.")
        elif highest_percent > 30:
            suggestions.append(f"📈 {highest_cat} comprises {highest_percent:.1f}% of your monthly expenses. Consider if this allocation aligns with your long-term financial goals and values.")
    
    # Under budget encouragement - growth mindset
    if analysis_data['total_spent'] < analysis_data['allowed_budget'] * 0.7:
        saved = analysis_data['saved_amount']
        save_percent = (saved / analysis_data['allowed_budget']) * 100
        suggestions.append(f"🌱 Exceptional financial discipline! You've preserved Rs {saved:.2f} ({save_percent:.0f}% of budget). Consider allocating these savings toward your most meaningful financial goals.")
    elif analysis_data['total_spent'] < analysis_data['allowed_budget'] * 0.8:
        saved = analysis_data['saved_amount']
        suggestions.append(f"💎 Smart financial management! You've maintained Rs {saved:.2f} in reserve. This buffer provides both security and opportunity.")
    
    # Rating-based suggestions - personalized coaching
    if rating == 'Smart':
        suggestions.append("🎯 Your financial acumen is impressive. You've mastered the balance between mindful spending and quality of life. Consider mentoring others on your approach.")
    elif rating == 'Moderate':
        suggestions.append("🎨 You're building solid financial foundations. With minor refinements, you'll achieve optimal spending efficiency. Focus on consistency and intentionality.")
    else:  # Wasteful
        suggestions.append("🚀 This moment represents your transformation opportunity. Every financial expert started exactly where you are now. Let's create a strategic action plan together.")
    
    return suggestions

def generate_graphs(user_id, year, month, analysis_data):
    """
    Generate matplotlib graphs and save to static folder
    Returns paths to generated graphs
    """
    if not analysis_data or analysis_data['total_spent'] == 0:
        return None, None
    
    # Graph 1: Enhanced pie chart with better design
    plt.figure(figsize=(10, 8))
    
    # Create custom color palette
    colors = ['#FF6B6B', '#4ECDC4', '#45B7D1', '#96CEB4', '#FFEAA7', '#DDA0DD', '#98D8C8', '#F7DC6F']
    
    # Create pie chart with enhanced styling
    wedges, texts, autotexts = plt.pie(
        list(analysis_data['category_totals'].values()), 
        labels=list(analysis_data['category_totals'].keys()), 
        autopct='%1.1f%%', 
        colors=colors, 
        startangle=90,
        shadow=True,
        explode=[0.05] * len(analysis_data['category_totals']),  # Slightly separate all slices
        textprops={'fontsize': 10, 'fontweight': 'bold'}
    )
    
    # Enhance the title
    plt.title(f'Spending by Category - {month}/{year}', 
              fontsize=16, fontweight='bold', pad=20, color='#2C3E50')
    
    # Add a circle in the center to make it a donut chart
    centre_circle = plt.Circle((0,0),0.70,fc='white')
    fig = plt.gcf()
    fig.gca().add_artist(centre_circle)
    
    # Equal aspect ratio ensures that pie is drawn as a circle
    plt.axis('equal')
    
    # Add legend with better positioning
    plt.legend(wedges, list(analysis_data['category_totals'].keys()), 
               loc="center left", 
               bbox_to_anchor=(1, 0, 0.5, 1),
               fontsize=10)
    
    pie_path = f'static/pie_chart_{user_id}_{year}_{month}.png'
    plt.savefig(pie_path, dpi=100, bbox_inches='tight')
    plt.close()
    
    # Graph 2: Enhanced scatter plot for Jan-Jun 6-month spending patterns
    plt.figure(figsize=(14, 8))
    
    # Get expenses for January to June of the current year
    jan_jun_expenses = Expense.query.filter(
        Expense.user_id == user_id,
        Expense.date >= datetime(year, 1, 1).date(),
        Expense.date <= datetime(year, 6, 30).date()
    ).order_by(Expense.date).all()
    
    if not jan_jun_expenses:
        return pie_path, None
    
    # Convert to DataFrame
    expenses_data = []
    for expense in jan_jun_expenses:
        expenses_data.append({
            'amount': expense.amount,
            'date': expense.date
        })
    
    df_6months = pd.DataFrame(expenses_data)
    df_6months['date'] = pd.to_datetime(df_6months['date'])
    
    # Group by date for daily totals
    daily_spending_6m = df_6months.groupby('date')['amount'].sum().reset_index()
    daily_spending_6m = daily_spending_6m.sort_values('date')
    
    # Calculate better y-axis limits
    max_daily = daily_spending_6m['amount'].max()
    min_daily = daily_spending_6m['amount'].min()
    avg_daily = daily_spending_6m['amount'].mean()
    
    # Set y-axis limits with better padding
    y_min = max(0, min_daily * 0.8)
    y_max = max_daily * 1.3
    
    # Create scatter plot with enhanced visibility
    plt.scatter(daily_spending_6m['date'], daily_spending_6m['amount'], 
                alpha=0.8, s=60, c='blue', label='Daily Spending', 
                edgecolors='darkblue', linewidth=1)
    
    # Add trend line to show pattern
    plt.plot(daily_spending_6m['date'], daily_spending_6m['amount'], 
             'b-', alpha=0.3, linewidth=1.5, label='Spending Trend')
    
    # Add average line
    plt.axhline(y=avg_daily, color='red', linestyle='--', linewidth=2, 
                label=f'6-Month Average (Rs {avg_daily:.2f})')
    
    # Add moving average for smoother pattern (7-day window for 6-month data)
    if len(daily_spending_6m) >= 7:
        moving_avg = daily_spending_6m['amount'].rolling(window=7, center=True).mean()
        plt.plot(daily_spending_6m['date'], moving_avg, 
                 'g-', linewidth=3, alpha=0.7, label='7-Day Moving Average')
    
    # Highlight current month data (if within Jan-Jun)
    if month <= 6:
        current_month_data = daily_spending_6m[daily_spending_6m['date'].dt.month == month]
        if not current_month_data.empty:
            plt.scatter(current_month_data['date'], current_month_data['amount'], 
                       alpha=1.0, s=100, c='orange', label=f'Current Month ({month}/{year})', 
                       edgecolors='darkorange', linewidth=2) 
    
    # Improve axis limits and formatting
    plt.ylim(y_min, y_max)
    plt.title(f'January-June {year} Spending Pattern Analysis', fontsize=14, fontweight='bold')
    plt.xlabel('Date', fontsize=12)
    plt.ylabel('Amount (Rs)', fontsize=12)
    plt.legend(fontsize=10)
    plt.grid(True, alpha=0.3)
    plt.xticks(rotation=45)
    
    # Add month separators for better pattern visibility (Jan-Jun only)
    for month_num in range(2, 7):  # February to June
        month_start = datetime(year, month_num, 1)
        plt.axvline(x=month_start, color='gray', linestyle=':', alpha=0.5, linewidth=1)
    
    # Add value labels on significant outliers
    for i, (date, amount) in enumerate(zip(daily_spending_6m['date'], daily_spending_6m['amount'])):
        if amount > avg_daily * 1.5 or amount < avg_daily * 0.5:  # Label major outliers
            plt.annotate(f'Rs{amount:.0f}', 
                        (date, amount), 
                        textcoords="offset points", 
                        xytext=(0,15), 
                        ha='center', 
                        fontsize=8,
                        bbox=dict(boxstyle='round,pad=0.3', facecolor='yellow', alpha=0.7))
    
    scatter_path = f'static/scatter_plot_{user_id}_{year}_{month}.png'
    plt.tight_layout()
    plt.savefig(scatter_path, dpi=120, bbox_inches='tight')
    plt.close()
    
    return pie_path, scatter_path

# Routes
@app.route('/')
def index():
    """Home page"""
    if 'user_id' in session:
        return redirect(url_for('dashboard'))
    return redirect(url_for('login'))

@app.route('/signup', methods=['GET', 'POST'])
def signup():
    """User registration"""
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        
        # Check if user already exists
        if User.query.filter_by(username=username).first():
            flash('Username already exists!')
            return redirect(url_for('signup'))
        
        # Create new user
        user = User(
            username=username,
            password_hash=hash_password(password)
        )
        
        db.session.add(user)
        db.session.commit()
        
        flash('Registration successful! Please login.')
        return redirect(url_for('login'))
    
    return render_template('signup.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    """User login"""
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        
        user = User.query.filter_by(username=username).first()
        
        if user and verify_password(password, user.password_hash):
            session['user_id'] = user.id
            session['username'] = user.username
            flash(f'Welcome back, {user.username}!')
            return redirect(url_for('dashboard'))
        else:
            flash('Invalid username or password')
    
    return render_template('login.html')

@app.route('/logout')
def logout():
    """User logout"""
    session.clear()
    return redirect(url_for('login'))

@app.route('/dashboard')
@login_required
def dashboard():
    """Display user dashboard with analysis"""
    # Get month and year from query parameters, default to current month
    year = int(request.args.get('year', datetime.now().year))
    month = int(request.args.get('month', datetime.now().month))
    
    # Get user data
    user = User.query.get(session['user_id'])
    if not user:
        return redirect(url_for('login'))
    
    # Get monthly analysis
    analysis = get_monthly_analysis(session['user_id'], year, month)
    
    # Calculate spending score and rating
    score, rating = calculate_spending_score(analysis, user)
    
    # Generate suggestions
    suggestions = generate_suggestions(analysis, score, rating)
    
    # Generate graphs
    pie_chart, scatter_plot = generate_graphs(session['user_id'], year, month, analysis)
    
    return render_template('dashboard.html', 
                         user=user, 
                         analysis=analysis, 
                         score=score, 
                         rating=rating,
                         suggestions=suggestions,
                         pie_chart=pie_chart,
                         scatter_plot=scatter_plot,
                         year=year,
                         month=month)

@app.route('/add_expense', methods=['GET', 'POST'])
@login_required
def add_expense():
    """Add new expense"""
    if request.method == 'POST':
        amount = float(request.form['amount'])
        category = request.form['category']
        date_str = request.form['date']
        description = request.form.get('description', '')
        
        # Parse date
        try:
            date = datetime.strptime(date_str, '%Y-%m-%d').date()
        except ValueError:
            date = datetime.now().date()
        
        # Create expense
        expense = Expense(
            user_id=session['user_id'],
            amount=amount,
            category=category,
            date=date,
            description=description
        )
        
        db.session.add(expense)
        db.session.commit()
        
        flash('Expense added successfully!')
        return redirect(url_for('dashboard'))
    
    return render_template('add_expense.html')

@app.route('/delete_expense/<int:expense_id>', methods=['POST'])
@login_required
def delete_expense(expense_id):
    """Delete an expense"""
    expense = Expense.query.get_or_404(expense_id)
    
    # Check if expense belongs to current user
    if expense.user_id != session['user_id']:
        flash('Unauthorized action!')
        return redirect(url_for('dashboard'))
    
    db.session.delete(expense)
    db.session.commit()
    
    flash('Expense deleted successfully!')
    return redirect(url_for('dashboard'))

@app.route('/history')
@login_required
def history():
    """Expense history page"""
    user_id = session['user_id']
    
    # Get all expenses grouped by month
    expenses = Expense.query.filter_by(user_id=user_id).order_by(Expense.date.desc()).all()
    
    # Group by month
    monthly_data = {}
    for expense in expenses:
        month_key = f"{expense.date.year}-{expense.date.month:02d}"
        if month_key not in monthly_data:
            monthly_data[month_key] = {
                'year': expense.date.year,
                'month': expense.date.month,
                'total': 0,
                'expenses': []
            }
        monthly_data[month_key]['total'] += expense.amount
        monthly_data[month_key]['expenses'].append(expense)
    
    # Sort by date (newest first)
    sorted_months = sorted(monthly_data.keys(), reverse=True)
    
    return render_template('history.html', monthly_data=monthly_data, sorted_months=sorted_months)

@app.route('/history/<int:year>/<int:month>')
@login_required
def history_details(year, month):
    """Detailed view for a specific month"""
    user_id = session['user_id']
    
    # Get expenses for the month
    expenses = Expense.query.filter(
        Expense.user_id == user_id,
        db.extract('year', Expense.date) == year,
        db.extract('month', Expense.date) == month
    ).order_by(Expense.date.desc()).all()
    
    # Calculate total
    total = sum(exp.amount for exp in expenses)
    
    return render_template('history_details.html', 
                         expenses=expenses, 
                         total=total, 
                         year=year, 
                         month=month)

def create_tables():
    """Create database tables with updated schema"""
    with app.app_context():
        # Drop all existing tables to start fresh
        db.drop_all()
        print("Dropped existing tables")
        
        # Create tables with new schema
        db.create_all()
        print("Database tables created successfully!")

# Initialize database and create tables
create_tables()

# Main execution
if __name__ == '__main__':
    app.run(debug=True)
