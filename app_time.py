from flask import Flask, request, jsonify, render_template
from flask_cors import CORS
from pymysql.constants import CLIENT
import pymysql
import os
from dotenv import load_dotenv
from models import 每日记录
from core.analyzer import 智能分析, 综合评估, 能量守恒检查
from werkzeug.exceptions import HTTPException

# 加载环境变量
result = load_dotenv()

app = Flask(__name__)
CORS(app) # 相当于给所有网页发一张通行证
app.json.ensure_ascii = False  # type: ignore[attr-defined]，终端输出中文，Flask 2.2+

# 在文件顶部加上 db_name 的环境变量读取
DB_NAME = os.environ.get('DB_NAME', 'test_db')

def get_db_connection():
    """
    获取数据库连接。
    如果数据库或数据表不存在，则自动创建。
    """
    # 1. 先连接到 MySQL 服务器（不指定具体数据库），用于检测和创建数据库
    init_conn = None
    try:
        init_conn = pymysql.connect(
            host=os.environ.get('DB_HOST', '127.0.0.1'),
            user=os.environ.get('DB_USER', 'root'),
            password=os.environ.get('DB_PASSWORD', '')
        )
        with init_conn.cursor() as init_cursor:
            init_cursor.execute(
                f"CREATE DATABASE IF NOT EXISTS {DB_NAME} "
                "DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;"
            )
        init_conn.commit()
    except Exception as e:
        print(f"⚠️ 数据库初始化失败（请检查 MySQL 服务或账号密码）: {e}")
        raise
    finally:
        if init_conn is not None:
            init_conn.close()

    # 2. 连接到具体的数据库，用于检测和创建数据表
    connection = pymysql.connect(
        host=os.environ.get('DB_HOST', '127.0.0.1'),
        user=os.environ.get('DB_USER', 'root'),
        password=os.environ.get('DB_PASSWORD', ''),
        database=DB_NAME,
        client_flag=CLIENT.CAPABILITIES | CLIENT.FOUND_ROWS
    )

    # 3. 自动创建数据表（如果不存在）
    create_table_sql = """
    CREATE TABLE IF NOT EXISTS time_records (
        id INT AUTO_INCREMENT PRIMARY KEY COMMENT '主键ID，自动递增',
        sleep_hours FLOAT NOT NULL DEFAULT 0 COMMENT '睡眠时长(小时)',
        study_hours FLOAT NOT NULL DEFAULT 0 COMMENT '学习时长(小时)',
        fun_hours FLOAT NOT NULL DEFAULT 0 COMMENT '娱乐时长(小时)',
        sport_hours FLOAT NOT NULL DEFAULT 0 COMMENT '运动时长(小时)',
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP COMMENT '记录创建时间'
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='每日时间记录表';
    """

    try:
        with connection.cursor() as cursor:
            cursor.execute(create_table_sql)
        connection.commit()
    except Exception:
        connection.close()
        raise

    # 4. 返回已经准备好表和库的连接对象
    return connection

# 渲染前端页面的路由
@app.route('/')
def index():
    return render_template('index.html')

# 1. 写一个 POST 接口，用来接收数据并存入数据库
@app.route('/api/time', methods=['POST'])
def add_time_record():
    # 获取前端发来的 JSON 数据
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"status": "error", "msg": "请求体必须是 JSON 对象"}), 400

    # 实例化即校验：数据不合法在这里被拦下，不会走到数据库
    try:
        今天的记录 = 每日记录(
            睡眠=data.get('sleep'), 学习=data.get('study'),  # type: ignore[arg-type]，标红了，由 post_init 保证
            娱乐=data.get('fun'), 运动=data.get('sport'),  # type: ignore[arg-type]
        )
    except ValueError as e:
        # 用户输入的问题：缺字段、类型错、超范围、睡眠为 0、总量超 24
        return jsonify({"status": "error", "msg": str(e)}), 400
    except Exception:
        # 走到这里说明是代码缺陷（NameError、AttributeError 之类），不是用户填错
        app.logger.exception('实例化 每日记录 时发生未预期异常')
        return jsonify({"status": "error", "msg": "服务器内部错误"}), 500

    # 数据写入数据库。连接先置 None，finally 里才能安全判断
    connection = None
    try:
        connection = get_db_connection()
        with connection.cursor() as cursor:
            sql = ("INSERT INTO time_records "
                   "(sleep_hours, study_hours, fun_hours, sport_hours) "
                   "VALUES (%s, %s, %s, %s)")
            cursor.execute(sql, (
                今天的记录.睡眠, 今天的记录.学习,
                今天的记录.娱乐, 今天的记录.运动,
            ))
        connection.commit()
    except Exception:
        # 错误原文只进日志：MySQL 报错里带用户名、主机、表名，不能给前端
        app.logger.exception("写入 time_records 失败")
        return jsonify({"status": "error", "msg": f"数据保存失败，请稍后重试"}), 500
    finally:
        if connection is not None:
            connection.close()

    # 分析不碰数据库，失败只降级。
    # 这里必须单独 try：数据已经 commit，若让异常冒出去返回 500，
    # 用户会以为没存上而重试，库里就会多出一条重复记录
    try:
        分析列表 = 智能分析(今天的记录)
        综合评价 = 综合评估(今天的记录)
        能量检查 = 能量守恒检查(今天的记录.剩余时间)
    except Exception:
        app.logger.exception('分析失败')
        分析列表, 综合评价, 能量检查 = [], '数据已保存，分析暂不可用，请勿重复提交', ''

    return jsonify({
        "status": "success",
        "msg": "时间数据已成功存入数据库！",
        "analysis": {
            "date": 今天的记录.日期,
            "total_hours": 今天的记录.总时间,
            "remaining_hours": 今天的记录.剩余时间,
            "smart_analysis": 分析列表,
            "overall_evaluation": 综合评价,
            "energy_conservation": 能量检查,
        }
    })

# 2. 新增 GET 接口：获取所有时间记录
@app.route('/api/time', methods=['GET'])
def get_all_time_records():
    try:
        connection = get_db_connection()
        
        # 这里要用 DictCursor，这样查询出来的每行数据都是一个字典（带字段名），方便转 JSON
        cursor = connection.cursor(pymysql.cursors.DictCursor) 
        
        sql = "SELECT * FROM time_records ORDER BY id DESC" # 按 id 倒序，最新存的排前面
        cursor.execute(sql)
        
        # 获取所有结果
        results = cursor.fetchall()
        connection.close()

        # 将字典列表直接返回，jsonify 会自动把它变成标准的 JSON 格式
        return jsonify({
            "status": "success",
            "total": len(results),
            "data": results
        })

    except Exception as e:
        return jsonify({"status": "error", "msg": f"查询报错: {str(e)}"}), 500

# 3. 新增 DELETE 接口：根据 id 删除某条记录
@app.route('/api/time/<int:record_id>', methods=['DELETE'])
def delete_time_record(record_id):
    try:
        connection = get_db_connection()
        cursor = connection.cursor()
        
        # 执行删除语句（这里的 %s 是安全传参，防止 SQL 注入）
        sql = "DELETE FROM time_records WHERE id = %s"
        cursor.execute(sql, (record_id,))
        connection.commit()

        affected = cursor.rowcount  # 先取数据
        connection.close()  # 再关连接，任何分支都不会漏
        
        # 判断是否真的删除了数据
        if affected == 0:
            return jsonify({"status": "error", "msg": f"找不到 id 为 {record_id} 的记录"}), 404

        return jsonify({"status": "success", "msg": f"成功删除 id 为 {record_id} 的记录！"})

    except Exception as e:
        return jsonify({"status": "error", "msg": f"删除报错: {str(e)}"}), 500

# 新增 PUT 接口：根据 id 更新数据
@app.route('/api/time/<int:record_id>', methods=['PUT'])
def update_time_record(record_id):
    # 1. 接收前端发来的新数据
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"status": "error", "msg": "请求体必须是 JSON 对象"}), 400

    required = ('sleep', 'study', 'fun', 'sport')
    missing = [k for k in required if k not in data]
    if missing:
        return jsonify({"status": "error", "msg": f"缺少字段: {', '.join(missing)}"}), 400

    sleep_h = data['sleep']
    study_h = data['study']
    fun_h = data['fun']
    sport_h = data['sport']

    try:
        connection = get_db_connection()
        cursor = connection.cursor()

        # 2. 执行更新语句（注意 WHERE 条件绝对不能漏）
        sql = """
            UPDATE time_records 
            SET sleep_hours = %s, study_hours = %s, fun_hours = %s, sport_hours = %s 
            WHERE id = %s
        """
        cursor.execute(sql, (sleep_h, study_h, fun_h, sport_h, record_id))
        connection.commit()

        affected = cursor.rowcount  # 先取数据
        connection.close()  # 再关连接

        # 3. 判断是否真的找到了这条数据并修改
        if affected == 0:
            return jsonify({"status": "error", "msg": f"找不到 id 为 {record_id} 的记录，更新失败"}), 404

        return jsonify({"status": "success", "msg": f"成功更新 id 为 {record_id} 的记录！"})

    except Exception as e:
        return jsonify({"status": "error", "msg": f"更新报错: {str(e)}"}), 500

# 全局错误兜底机制
@app.errorhandler(Exception)
def 兜底(e):
    if isinstance(e, HTTPException):    # 404/405 原样放行，不能变成 500
        return e
    app.logger.exception('未处理异常')
    return jsonify({"status": "error", "msg": "服务器内部错误"}), 500
    
if __name__ == '__main__':
    app.run(debug=True)