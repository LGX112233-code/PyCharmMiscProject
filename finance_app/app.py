"""
个人财务记账与消费分析系统 - 主应用
"""
import os
import csv
import io
from datetime import datetime, timedelta, timezone
from functools import wraps
from flask import (
    Flask, render_template, request, redirect, url_for,
    session, flash, jsonify, make_response
)
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash

# ==================== 应用初始化 ====================
app = Flask(__name__)
app.config['SECRET_KEY'] = 'finance-app-secret-key-change-in-production'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///finance.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)

# ==================== 数据模型 ====================

class User(db.Model):
    """用户表"""
    __tablename__ = 'users'
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
    records = db.relationship('Record', backref='user', lazy=True, cascade='all, delete-orphan')

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)


class Record(db.Model):
    """收支记录表"""
    __tablename__ = 'records'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    type = db.Column(db.String(10), nullable=False)  # 'income' 或 'expense'
    category = db.Column(db.String(50), nullable=False)
    amount = db.Column(db.Float, nullable=False)
    description = db.Column(db.String(200))
    date = db.Column(db.Date, nullable=False, default=lambda: datetime.now(timezone.utc).date())
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))

    def to_dict(self):
        return {
            'id': self.id,
            'type': self.type,
            'category': self.category,
            'amount': self.amount,
            'description': self.description,
            'date': self.date.strftime('%Y-%m-%d'),
        }


# 预设分类
EXPENSE_CATEGORIES = [
    '餐饮美食', '交通出行', '购物消费', '住房物业',
    '医疗健康', '教育学习', '休闲娱乐', '通讯网络',
    '服饰美容', '人情往来', '生活日用', '其他支出'
]

INCOME_CATEGORIES = [
    '工资薪酬', '奖金绩效', '投资收益', '兼职副业',
    '红包收入', '退款报销', '其他收入'
]


# ==================== 登录装饰器 ====================

def login_required(f):
    """要求登录的装饰器"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            flash('请先登录后再访问', 'warning')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function


# ==================== 认证路由 ====================

@app.route('/')
def index():
    if 'user_id' in session:
        return redirect(url_for('dashboard'))
    return redirect(url_for('login'))


@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')

        if not username or not password:
            flash('请输入用户名和密码', 'danger')
            return render_template('login.html')

        user = User.query.filter_by(username=username).first()
        if user is None or not user.check_password(password):
            flash('用户名或密码错误', 'danger')
            return render_template('login.html')

        session['user_id'] = user.id
        session['username'] = user.username
        flash(f'欢迎回来，{user.username}！', 'success')
        return redirect(url_for('dashboard'))

    return render_template('login.html')


@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        email = request.form.get('email', '').strip()
        password = request.form.get('password', '')
        confirm_password = request.form.get('confirm_password', '')

        # 验证
        errors = []
        if not username or len(username) < 2:
            errors.append('用户名至少需要2个字符')
        if not email or '@' not in email:
            errors.append('请输入有效的邮箱地址')
        if len(password) < 6:
            errors.append('密码至少需要6个字符')
        if password != confirm_password:
            errors.append('两次密码输入不一致')

        if User.query.filter_by(username=username).first():
            errors.append('用户名已被注册')
        if User.query.filter_by(email=email).first():
            errors.append('邮箱已被注册')

        if errors:
            for e in errors:
                flash(e, 'danger')
            return render_template('register.html')

        user = User(username=username, email=email)
        user.set_password(password)
        db.session.add(user)
        db.session.commit()

        flash('注册成功，请登录！', 'success')
        return redirect(url_for('login'))

    return render_template('register.html')


@app.route('/logout')
def logout():
    session.clear()
    flash('已退出登录', 'info')
    return redirect(url_for('login'))


# ==================== 核心功能路由 ====================

@app.route('/dashboard')
@login_required
def dashboard():
    """主看板页面"""
    user_id = session['user_id']
    today = datetime.now(timezone.utc).date()
    month_start = today.replace(day=1)

    # 本月汇总
    month_records = Record.query.filter(
        Record.user_id == user_id,
        Record.date >= month_start,
        Record.date <= today
    ).all()

    total_income = sum(r.amount for r in month_records if r.type == 'income')
    total_expense = sum(r.amount for r in month_records if r.type == 'expense')

    # 今日支出
    today_expense = sum(
        r.amount for r in month_records
        if r.type == 'expense' and r.date == today
    )

    # 最近记录
    recent_records = Record.query.filter_by(user_id=user_id)\
        .order_by(Record.date.desc(), Record.created_at.desc())\
        .limit(10).all()

    return render_template('dashboard.html',
        total_income=total_income,
        total_expense=total_expense,
        balance=total_income - total_expense,
        today_expense=today_expense,
        recent_records=recent_records,
    )


@app.route('/records')
@login_required
def records():
    """记录列表页"""
    user_id = session['user_id']
    page = request.args.get('page', 1, type=int)
    per_page = 20
    type_filter = request.args.get('type', '')
    category_filter = request.args.get('category', '')
    month = request.args.get('month', '')

    query = Record.query.filter_by(user_id=user_id)

    if type_filter:
        query = query.filter_by(type=type_filter)
    if category_filter:
        query = query.filter_by(category=category_filter)
    if month:
        try:
            year, month_num = month.split('-')
            start = datetime(int(year), int(month_num), 1).date()
            if int(month_num) == 12:
                end = datetime(int(year) + 1, 1, 1).date()
            else:
                end = datetime(int(year), int(month_num) + 1, 1).date()
            query = query.filter(Record.date >= start, Record.date < end)
        except (ValueError, IndexError):
            pass

    pagination = query.order_by(
        Record.date.desc(), Record.created_at.desc()
    ).paginate(page=page, per_page=per_page, error_out=False)

    return render_template('records.html',
        records=pagination.items,
        pagination=pagination,
        type_filter=type_filter,
        category_filter=category_filter,
        month=month,
        expense_categories=EXPENSE_CATEGORIES,
        income_categories=INCOME_CATEGORIES,
    )


@app.route('/record/add', methods=['GET', 'POST'])
@login_required
def add_record():
    """添加记录"""
    if request.method == 'POST':
        user_id = session['user_id']
        record_type = request.form.get('type')
        category = request.form.get('category')
        amount = request.form.get('amount', type=float)
        description = request.form.get('description', '').strip()
        date_str = request.form.get('date')

        errors = []
        if record_type not in ('income', 'expense'):
            errors.append('请选择收支类型')
        if not category:
            errors.append('请选择分类')
        if not amount or amount <= 0:
            errors.append('请输入有效金额')
        if not date_str:
            errors.append('请选择日期')

        if errors:
            for e in errors:
                flash(e, 'danger')
            return render_template('add_record.html',
                expense_categories=EXPENSE_CATEGORIES,
                income_categories=INCOME_CATEGORIES,
                today=datetime.now(timezone.utc),
            )

        try:
            record_date = datetime.strptime(date_str, '%Y-%m-%d').date()
        except ValueError:
            flash('日期格式无效', 'danger')
            return render_template('add_record.html',
                expense_categories=EXPENSE_CATEGORIES,
                income_categories=INCOME_CATEGORIES,
                today=datetime.now(timezone.utc),
            )

        record = Record(
            user_id=user_id,
            type=record_type,
            category=category,
            amount=amount,
            description=description,
            date=record_date,
        )
        db.session.add(record)
        db.session.commit()

        flash('记录添加成功！', 'success')
        return redirect(url_for('records'))

    return render_template('add_record.html',
        expense_categories=EXPENSE_CATEGORIES,
        income_categories=INCOME_CATEGORIES,
        today=datetime.now(timezone.utc),
    )


@app.route('/record/<int:record_id>/edit', methods=['GET', 'POST'])
@login_required
def edit_record(record_id):
    """编辑记录"""
    record = Record.query.get_or_404(record_id)
    if record.user_id != session['user_id']:
        flash('无权操作此记录', 'danger')
        return redirect(url_for('records'))

    if request.method == 'POST':
        record.type = request.form.get('type')
        record.category = request.form.get('category')
        record.amount = request.form.get('amount', type=float)
        record.description = request.form.get('description', '').strip()
        try:
            record.date = datetime.strptime(
                request.form.get('date'), '%Y-%m-%d'
            ).date()
        except ValueError:
            flash('日期格式无效', 'danger')
            return render_template('edit_record.html', record=record,
                expense_categories=EXPENSE_CATEGORIES,
                income_categories=INCOME_CATEGORIES,
            )

        if record.amount <= 0:
            flash('金额必须大于0', 'danger')
            return render_template('edit_record.html', record=record,
                expense_categories=EXPENSE_CATEGORIES,
                income_categories=INCOME_CATEGORIES,
            )

        db.session.commit()
        flash('记录更新成功！', 'success')
        return redirect(url_for('records'))

    return render_template('edit_record.html', record=record,
        expense_categories=EXPENSE_CATEGORIES,
        income_categories=INCOME_CATEGORIES,
    )


@app.route('/record/<int:record_id>/delete', methods=['POST'])
@login_required
def delete_record(record_id):
    """删除记录"""
    record = Record.query.get_or_404(record_id)
    if record.user_id != session['user_id']:
        return jsonify({'success': False, 'message': '无权操作'}), 403

    db.session.delete(record)
    db.session.commit()
    flash('记录已删除', 'info')
    return redirect(url_for('records'))


# ==================== 数据分析 API ====================

@app.route('/api/stats/summary')
@login_required
def api_summary():
    """月度收支汇总"""
    user_id = session['user_id']
    month = request.args.get('month', datetime.now(timezone.utc).strftime('%Y-%m'))

    try:
        year, month_num = month.split('-')
        start = datetime(int(year), int(month_num), 1).date()
        if int(month_num) == 12:
            end = datetime(int(year) + 1, 1, 1).date()
        else:
            end = datetime(int(year), int(month_num) + 1, 1).date()
    except (ValueError, IndexError):
        return jsonify({'error': '无效的月份格式'}), 400

    records = Record.query.filter(
        Record.user_id == user_id,
        Record.date >= start,
        Record.date < end,
    ).all()

    total_income = sum(r.amount for r in records if r.type == 'income')
    total_expense = sum(r.amount for r in records if r.type == 'expense')

    # 分类统计
    expense_by_category = {}
    income_by_category = {}
    for r in records:
        if r.type == 'expense':
            expense_by_category[r.category] = \
                expense_by_category.get(r.category, 0) + r.amount
        else:
            income_by_category[r.category] = \
                income_by_category.get(r.category, 0) + r.amount

    return jsonify({
        'total_income': round(total_income, 2),
        'total_expense': round(total_expense, 2),
        'balance': round(total_income - total_expense, 2),
        'expense_by_category': expense_by_category,
        'income_by_category': income_by_category,
    })


@app.route('/api/stats/trend')
@login_required
def api_trend():
    """月度趋势（最近6个月）"""
    user_id = session['user_id']
    months = []
    today = datetime.now(timezone.utc).date()

    for i in range(5, -1, -1):
        d = today.replace(day=1) - timedelta(days=1)
        d = d.replace(day=1)
        for _ in range(i):
            if d.month == 12:
                d = d.replace(year=d.year + 1, month=1)
            else:
                d = d.replace(month=d.month + 1)
        months.append(d)

    trend = []
    for m_start in months:
        if m_start.month == 12:
            m_end = m_start.replace(year=m_start.year + 1, month=1)
        else:
            m_end = m_start.replace(month=m_start.month + 1)

        records = Record.query.filter(
            Record.user_id == user_id,
            Record.date >= m_start,
            Record.date < m_end,
        ).all()

        income = sum(r.amount for r in records if r.type == 'income')
        expense = sum(r.amount for r in records if r.type == 'expense')
        trend.append({
            'month': m_start.strftime('%Y-%m'),
            'label': m_start.strftime('%m月'),
            'income': round(income, 2),
            'expense': round(expense, 2),
        })

    return jsonify(trend)


@app.route('/api/stats/daily')
@login_required
def api_daily():
    """本月每日支出趋势"""
    user_id = session['user_id']
    today = datetime.now(timezone.utc).date()
    month_start = today.replace(day=1)

    records = Record.query.filter(
        Record.user_id == user_id,
        Record.date >= month_start,
        Record.date <= today,
        Record.type == 'expense',
    ).all()

    # 按天聚合
    daily = {}
    for r in records:
        day = r.date.day
        daily[day] = daily.get(day, 0) + r.amount

    # 填充整月
    import calendar
    days_in_month = calendar.monthrange(today.year, today.month)[1]
    result = []
    for d in range(1, days_in_month + 1):
        result.append({
            'day': d,
            'amount': round(daily.get(d, 0), 2),
        })

    return jsonify(result)


# ==================== 数据导出 ====================

@app.route('/export/csv')
@login_required
def export_csv():
    """导出数据为CSV"""
    user_id = session['user_id']
    records = Record.query.filter_by(user_id=user_id)\
        .order_by(Record.date.desc()).all()

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(['日期', '类型', '分类', '金额', '备注'])
    for r in records:
        writer.writerow([
            r.date.strftime('%Y-%m-%d'),
            '收入' if r.type == 'income' else '支出',
            r.category,
            r.amount,
            r.description or '',
        ])

    response = make_response(output.getvalue())
    response.headers['Content-Type'] = 'text/csv; charset=utf-8-sig'
    response.headers['Content-Disposition'] = \
        f'attachment; filename=finance_{datetime.now(timezone.utc).strftime("%Y%m%d")}.csv'
    return response


# ==================== 应用启动 ====================

def init_db():
    """初始化数据库和示例数据"""
    with app.app_context():
        db.create_all()
        # 如果没有任何用户，创建演示账号
        if not User.query.first():
            demo = User(username='demo', email='demo@example.com')
            demo.set_password('demo123')
            db.session.add(demo)
            db.session.commit()

            # 添加示例数据
            sample_records = [
                Record(user_id=demo.id, type='income', category='工资薪酬',
                       amount=15000, description='6月工资', date=datetime(2026, 7, 1).date()),
                Record(user_id=demo.id, type='expense', category='餐饮美食',
                       amount=35, description='午餐外卖', date=datetime(2026, 7, 2).date()),
                Record(user_id=demo.id, type='expense', category='交通出行',
                       amount=200, description='地铁充值', date=datetime(2026, 7, 3).date()),
                Record(user_id=demo.id, type='expense', category='购物消费',
                       amount=599, description='蓝牙耳机', date=datetime(2026, 7, 4).date()),
                Record(user_id=demo.id, type='expense', category='休闲娱乐',
                       amount=120, description='电影票', date=datetime(2026, 7, 5).date()),
                Record(user_id=demo.id, type='expense', category='餐饮美食',
                       amount=28, description='早餐', date=datetime(2026, 7, 6).date()),
                Record(user_id=demo.id, type='expense', category='生活日用',
                       amount=89, description='超市购物', date=datetime(2026, 7, 7).date()),
                Record(user_id=demo.id, type='income', category='兼职副业',
                       amount=2000, description='周末兼职', date=datetime(2026, 7, 5).date()),
                Record(user_id=demo.id, type='expense', category='通讯网络',
                       amount=99, description='手机话费', date=datetime(2026, 7, 3).date()),
                Record(user_id=demo.id, type='expense', category='服饰美容',
                       amount=350, description='T恤', date=datetime(2026, 7, 6).date()),
            ]
            for r in sample_records:
                db.session.add(r)
            db.session.commit()
            print('[INFO] 已创建演示账号 (demo / demo123) 及示例数据')


if __name__ == '__main__':
    init_db()
    app.run(debug=True, host='0.0.0.0', port=5000)
