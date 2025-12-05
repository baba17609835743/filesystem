import os
import sys
import json
import sqlite3
import requests
from datetime import datetime
from io import BytesIO
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
from flask import Flask, render_template, request, redirect, url_for, session, jsonify, send_file, flash

# 确保可以导入本地模块
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

# 尝试导入爬虫模块
try:
    import dify_baidu_spider
except ImportError:
    print("警告: 无法导入dify_baidu_spider模块，百度搜索功能可能无法正常使用")

try:
    import yaan_gov_spider
except ImportError:
    print("警告: 无法导入yaan_gov_spider模块，雅安政府网站搜索功能可能无法正常使用")

app = Flask(__name__)
app.secret_key = 'your-secret-key-here'

# 初始化数据库
def init_db():
    conn = sqlite3.connect('data.db')
    c = conn.cursor()
    # 创建用户表
    c.execute('''
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE NOT NULL,
        password TEXT NOT NULL
    )
    ''')
    # 创建数据仓库表
    c.execute('''
    CREATE TABLE IF NOT EXISTS data_repository (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        keyword TEXT NOT NULL,
        title TEXT NOT NULL,
        summary TEXT,
        url TEXT,
        cover_url TEXT,
        create_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    ''')
    # 插入默认管理员用户
    try:
        c.execute("INSERT INTO users (username, password) VALUES (?, ?)", ('admin', 'admin888'))
    except sqlite3.IntegrityError:
        pass  # 用户已存在
    conn.commit()
    conn.close()

# 登录页面
@app.route('/', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        conn = sqlite3.connect('data.db')
        c = conn.cursor()
        c.execute("SELECT * FROM users WHERE username=? AND password=?", (username, password))
        user = c.fetchone()
        conn.close()
        if user:
            session['logged_in'] = True
            session['username'] = username
            return redirect(url_for('dashboard'))
        else:
            return render_template('login.html', error='用户名或密码错误')
    return render_template('login.html')

# 后台首页
@app.route('/dashboard')
def dashboard():
    if not session.get('logged_in'):
        return redirect(url_for('login'))
    return render_template('dashboard.html', username=session['username'])

# 获取天气信息
@app.route('/weather', methods=['POST'])
def get_weather():
    if not session.get('logged_in'):
        return jsonify({'error': '请先登录'})
    
    city = request.json.get('city')
    if not city:
        return jsonify({'error': '请提供城市名称'})
    
    try:
        # 使用和风天气API示例（需要替换为实际可用的API）
        # 这里使用模拟数据，实际应用中应使用真实的天气API
        weather_data = {
            'city': city,
            'temperature': '25°C',
            'weather': '晴',
            'humidity': '45%',
            'wind': '西北风3级',
            'background_color': '#87CEEB'  # 晴天的背景色
        }
        
        # 根据天气状况设置不同的背景色
        weather_map = {
            '晴': '#87CEEB',
            '多云': '#B0C4DE',
            '阴': '#708090',
            '小雨': '#4682B4',
            '中雨': '#5F9EA0',
            '大雨': '#1E90FF',
            '雪': '#F0F8FF'
        }
        
        if weather_data['weather'] in weather_map:
            weather_data['background_color'] = weather_map[weather_data['weather']]
        
        return jsonify(weather_data)
    except Exception as e:
        return jsonify({'error': f'获取天气信息失败: {str(e)}'})

# 执行搜索
@app.route('/search', methods=['POST'])
def search():
    if not session.get('logged_in'):
        return redirect(url_for('login'))
    keyword = request.form['keyword']
    try:
        # 初始化整合结果
        combined_results = {
            "total_results": 0,
            "search_keywords": keyword,
            "results": []
        }
        
        # 收集各数据源的结果
        all_results = []
        processed_urls = set()  # 用于去重
        
        # 1. 调用百度爬虫
        if 'dify_baidu_spider' in sys.modules:
            baidu_result = dify_baidu_spider.main(keyword)
            if isinstance(baidu_result, str):
                baidu_data = json.loads(baidu_result)
                baidu_results = baidu_data.get('result', {}).get('results', [])
                # 添加来源标识并去重
                for item in baidu_results:
                    if item.get('URL') not in processed_urls:
                        item['来源'] = '百度搜索'
                        processed_urls.add(item.get('URL'))
                        all_results.append(item)
        
        # 2. 调用雅安政府网站爬虫
        if 'yaan_gov_spider' in sys.modules:
            yaan_result = yaan_gov_spider.main(keyword)
            if isinstance(yaan_result, str):
                yaan_data = json.loads(yaan_result)
                yaan_results = yaan_data.get('result', {}).get('results', [])
                # 去重
                for item in yaan_results:
                    if item.get('URL') not in processed_urls:
                        processed_urls.add(item.get('URL'))
                        all_results.append(item)
        
        # 更新整合结果
        combined_results['total_results'] = len(all_results)
        combined_results['results'] = all_results
        
        return render_template('search_results.html', results=combined_results, keyword=keyword)
    except Exception as e:
        return render_template('search_results.html', error=str(e), keyword=keyword)

# 保存数据到数据库
@app.route('/save_data', methods=['POST'])
def save_data():
    if not session.get('logged_in'):
        return redirect(url_for('login'))
    import json
    data_to_save = json.loads(request.form['data'])
    conn = sqlite3.connect('data.db')
    c = conn.cursor()
    for item in data_to_save:
        c.execute(
            "INSERT INTO data_repository (keyword, title, summary, url, cover_url) VALUES (?, ?, ?, ?, ?)",
            (item['关键词'], item['标题'], item['摘要'], item['URL'], item['封面URL'])
        )
    conn.commit()
    conn.close()
    return jsonify({'success': True, 'message': '数据保存成功'})

# 查看数据仓库
@app.route('/repository')
def repository():
    if not session.get('logged_in'):
        return redirect(url_for('login'))
    conn = sqlite3.connect('data.db')
    c = conn.cursor()
    
    # 获取筛选参数
    keyword_filter = request.args.get('keyword', '')
    date_filter = request.args.get('date', '')
    
    # 构建查询语句
    query = "SELECT * FROM data_repository WHERE 1=1"
    params = []
    
    if keyword_filter:
        query += " AND (keyword LIKE ? OR title LIKE ? OR summary LIKE ?)"
        search_term = f"%{keyword_filter}%"
        params.extend([search_term, search_term, search_term])
    
    if date_filter:
        query += " AND date(create_time) = ?"
        params.append(date_filter)
    
    query += " ORDER BY create_time DESC"
    
    c.execute(query, params)
    data = c.fetchall()
    conn.close()
    
    # 转换为字典格式
    records = []
    for row in data:
        records.append({
            'id': row[0],
            'keyword': row[1],
            'title': row[2],
            'summary': row[3],
            'url': row[4],
            'cover_url': row[5],
            'create_time': row[6]
        })
    
    return render_template('repository.html', records=records, session=session, request=request)

# 退出登录
@app.route('/logout')
def logout():
    session.pop('logged_in', None)
    session.pop('username', None)
    return redirect(url_for('login'))

# 生成PDF报告
@app.route('/generate_pdf', methods=['POST'])
def generate_pdf():
    if not session.get('logged_in'):
        return redirect(url_for('login'))
    
    # 获取选中的数据ID列表
    selected_ids = request.form.getlist('selected_ids')
    
    if not selected_ids:
        flash('请选择要生成报告的数据！')
        return redirect(url_for('repository'))
    
    # 从数据库获取选中的数据
    conn = sqlite3.connect('data.db')
    c = conn.cursor()
    placeholders = ','.join('?' for _ in selected_ids)
    c.execute(f"SELECT * FROM data_repository WHERE id IN ({placeholders}) ORDER BY create_time DESC", selected_ids)
    data = c.fetchall()
    conn.close()
    
    # 创建PDF
    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4)
    
    # 设置样式
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        'CustomTitle',
        parent=styles['Heading1'],
        fontSize=24,
        textColor=colors.HexColor('#1a365d'),
        spaceAfter=30
    )
    subtitle_style = ParagraphStyle(
        'CustomSubtitle',
        parent=styles['Heading2'],
        fontSize=18,
        textColor=colors.HexColor('#2c5282'),
        spaceAfter=15
    )
    content_style = ParagraphStyle(
        'CustomContent',
        parent=styles['Normal'],
        fontSize=12,
        leading=18,
        spaceAfter=12
    )
    
    # 构建PDF内容
    elements = []
    
    # 添加标题
    elements.append(Paragraph("智能瞭望数据分析报告", title_style))
    elements.append(Paragraph(f"生成日期: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}", content_style))
    elements.append(Spacer(1, 20))
    
    # 添加数据内容
    for row in data:
        elements.append(Paragraph(f"<b>标题:</b> {row[2]}", subtitle_style))
        elements.append(Paragraph(f"<b>关键词:</b> {row[1]}", content_style))
        elements.append(Paragraph(f"<b>摘要:</b> {row[3] if row[3] else '暂无摘要'}", content_style))
        elements.append(Paragraph(f"<b>URL:</b> {row[4]}", content_style))
        elements.append(Paragraph(f"<b>创建时间:</b> {row[6]}", content_style))
        elements.append(Spacer(1, 20))
    
    # 构建PDF
    doc.build(elements)
    
    # 返回生成的PDF
    buffer.seek(0)
    return send_file(buffer, as_attachment=True, download_name=f"report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf", mimetype='application/pdf')

if __name__ == '__main__':
    # 确保templates目录存在
    if not os.path.exists('templates'):
        os.makedirs('templates')
    # 初始化数据库
    init_db()
    # 运行应用，使用8080端口避免冲突
    app.run(debug=True, port=8080)