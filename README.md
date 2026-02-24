# Smart Expense Tracker & Spending Advisor

A complete Flask web application for expense tracking, spending analysis, and financial recommendations.

## Features

- **User Management**: Signup, login, and profile management
- **Expense Tracking**: Add expenses with categories and dates
- **Spending Analysis**: Monthly analysis with Pandas
- **Spending Rating**: Smart scoring system (0-100)
- **Suggestions**: AI-powered spending recommendations
- **Visualizations**: Matplotlib graphs (pie charts, scatter plots)
- **History**: Monthly expense history and detailed views

## Quick Start

1. **Install Dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

2. **Run the Application**:
   ```bash
   python app.py
   ```

3. **Open in Browser**:
   Navigate to `http://127.0.0.1:5000`

## User Flow

1. **Signup**: Create account with salary and saving/expense percentages
2. **Login**: Access your dashboard
3. **Add Expenses**: Record daily expenses with categories
4. **View Dashboard**: See analysis, scores, and suggestions
5. **Check History**: Review monthly spending patterns

## Database Schema

### Users Table
- `id`: Primary key
- `username`: Unique username
- `password_hash`: SHA-256 hashed password
- `salary`: Monthly salary
- `saving_percent`: Percentage for savings
- `expense_percent`: Percentage for expenses

### Expenses Table
- `id`: Primary key
- `user_id`: Foreign key to Users table
- `amount`: Expense amount
- `category`: Expense category
- `date`: Expense date

## Analysis Logic

### Monthly Analysis Engine
The system uses Pandas for comprehensive spending analysis:

1. **Budget Calculation**:
   ```
   allowed_budget = salary × expense_percent
   ```

2. **Spending Metrics**:
   - Total spending for the month
   - Remaining amount (budget - spent)
   - Saved amount (positive remaining)
   - Category-wise totals and percentages
   - Daily spending trends

3. **Data Processing**:
   - Expenses converted to Pandas DataFrame
   - Grouped by category for analysis
   - Daily aggregation for trend detection

### Scoring Logic

**Base Score**: 100 points

**Deduction Rules**:
- **Category Dominance**: Any category > 40% → -25 points
- **Increasing Trend**: Spending rising through month → -15 points
- **Over Budget**: Total spent > allowed budget → -30 points

**Bonus Rules**:
- **Under Budget**: Total spent < allowed budget → +10 points

**Rating Scale**:
- **80-100**: Smart Spender
- **50-79**: Moderate Spender
- **0-49**: Wasteful Spender

### Suggestion Engine

Generates contextual suggestions based on:

1. **Overspending Detection**:
   - Warns when spending exceeds budget
   - Shows overspend amount

2. **Category Analysis**:
   - Identifies dominant categories (>30%)
   - Recommends reduction strategies

3. **Trend Detection**:
   - Detects increasing spending patterns
   - Alerts to monitor daily expenses

4. **Positive Reinforcement**:
   - Encourages savings when under budget
   - Provides rating-based feedback

### Graph Logic

**Pie Chart**:
- Shows category distribution for selected month
- Uses different colors for each category
- Displays percentages on chart

**Scatter Plot**:
- Daily spending as points
- Average daily spending as trend line
- Shows spending patterns over time

## File Structure

```
expense/
├── app.py                 # Main application file
├── requirements.txt       # Python dependencies
├── templates/            # HTML templates
│   ├── base.html        # Base template
│   ├── login.html       # Login page
│   ├── signup.html      # Signup page
│   ├── dashboard.html   # Main dashboard
│   ├── add_expense.html # Add expense form
│   ├── history.html     # Monthly history
│   └── history_details.html # Monthly details
└── static/              # Generated graphs
    ├── pie_chart_*.png
    └── scatter_plot_*.png
```

## Technical Implementation

### Core Technologies
- **Flask**: Web framework
- **SQLAlchemy**: ORM for database operations
- **SQLite**: Database storage
- **Pandas**: Data analysis
- **Matplotlib**: Graph generation
- **Bootstrap**: UI styling
- **Jinja2**: Template engine

### Key Functions

1. **`get_monthly_analysis()`**: Core analysis engine using Pandas
2. **`calculate_spending_score()`**: Implements scoring algorithm
3. **`generate_suggestions()`**: Creates personalized recommendations
4. **`generate_graphs()`**: Produces matplotlib visualizations

### Security Features
- Password hashing with SHA-256
- Session-based authentication
- Input validation and sanitization
- SQL injection prevention via ORM

## API Endpoints

- `GET/POST /` - Home/redirect to dashboard
- `GET/POST /signup` - User registration
- `GET/POST /login` - User authentication
- `GET /logout` - User logout
- `GET /dashboard` - Main dashboard with analysis
- `GET/POST /add_expense` - Add new expense
- `GET /history` - Monthly expense history
- `GET /history/<year>/<month>` - Detailed monthly view

## Data Flow

1. **User Registration**: Creates user record with financial settings
2. **Expense Entry**: Stores expense with user association
3. **Analysis Request**: Retrieves expenses for specified month
4. **Data Processing**: Converts to DataFrame for analysis
5. **Score Calculation**: Applies scoring algorithm
6. **Suggestion Generation**: Creates recommendations
7. **Graph Generation**: Creates visualizations
8. **Dashboard Display**: Shows comprehensive view

## Performance Considerations

- Database queries optimized with proper indexing
- Graphs cached in static folder
- Efficient Pandas operations
- Minimal memory footprint
- Fast page loads with Bootstrap CDN

## Future Enhancements

- Export functionality (PDF/Excel)
- Budget alerts via email
- Mobile responsive design
- Advanced analytics
- Multiple currency support
- Recurring expenses
- Investment tracking

## Troubleshooting

### Common Issues

1. **Database Error**: Ensure SQLite is available
2. **Graph Not Showing**: Check matplotlib backend
3. **Login Issues**: Verify password hashing
4. **Slow Performance**: Check database size

### Debug Mode

Enable debug mode in `app.py`:
```python
app.run(debug=True)
```

This provides detailed error messages and auto-reload on code changes.

## License

This project is for educational purposes. Feel free to modify and distribute according to your needs.
