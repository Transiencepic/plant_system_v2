# db_sqlite.py
import sqlite3
import os
from datetime import datetime

# 数据库文件路径
DB_PATH = "data/plant_data.db"

def init_db():
    """初始化数据库表（如果不存在则创建）"""
    # 确保data目录存在
    os.makedirs('data', exist_ok=True)
    
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    
    # 创建传感器数据表
    c.execute('''
        CREATE TABLE IF NOT EXISTS sensor_data (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
            temperature REAL,
            humidity REAL,
            soil_moisture INTEGER
        )
    ''')
    
    conn.commit()
    conn.close()
    print("[SQLite] 数据库初始化完成")

def write_sensor_data(temperature, humidity, soil_moisture):
    """写入一条传感器数据"""
    try:
        conn = sqlite3.connect(DB_PATH)
        c = conn.cursor()
        c.execute('''
            INSERT INTO sensor_data (temperature, humidity, soil_moisture)
            VALUES (?, ?, ?)
        ''', (temperature, humidity, soil_moisture))
        conn.commit()
        conn.close()
        return True
    except Exception as e:
        print(f"[SQLite] 写入失败: {e}")
        return False

def query_latest_data():
    """查询最新一条传感器数据"""
    try:
        conn = sqlite3.connect(DB_PATH)
        c = conn.cursor()
        c.execute('''
            SELECT temperature, humidity, soil_moisture, timestamp
            FROM sensor_data 
            ORDER BY timestamp DESC 
            LIMIT 1
        ''')
        row = c.fetchone()
        conn.close()
        
        if row:
            return {
                "temperature": row[0],
                "humidity": row[1],
                "moisture": row[2],  # 注意字段名是 moisture，和原db_client保持一致
                "timestamp": row[3]
            }
        return {}
    except Exception as e:
        print(f"[SQLite] 查询失败: {e}")
        return {}

def query_history_data(hours=24, limit=100):
    """查询历史数据"""
    try:
        conn = sqlite3.connect(DB_PATH)
        c = conn.cursor()
        c.execute('''
            SELECT timestamp, temperature, humidity, soil_moisture
            FROM sensor_data
            WHERE timestamp >= datetime('now', ?)
            ORDER BY timestamp ASC
            LIMIT ?
        ''', (f'-{hours} hours', limit))
        rows = c.fetchall()
        conn.close()
        
        result = []
        for row in rows:
            result.append({
                "time": row[0],
                "temperature": row[1],
                "humidity": row[2],
                "moisture": row[3]
            })
        return result
    except Exception as e:
        print(f"[SQLite] 历史查询失败: {e}")
        return []

def get_last_seen():
    """获取最后一条数据的时间"""
    try:
        conn = sqlite3.connect(DB_PATH)
        c = conn.cursor()
        c.execute('SELECT MAX(timestamp) FROM sensor_data')
        row = c.fetchone()
        conn.close()
        if row and row[0]:
            return datetime.fromisoformat(row[0])
        return None
    except Exception as e:
        print(f"[SQLite] 获取最后时间失败: {e}")
        return None

# 初始化数据库
if __name__ == "__main__":
    init_db()
    print("✅ SQLite数据库准备就绪")
    
    # ===== 新增测试代码开始 =====
    # 写入一条测试数据
    success = write_sensor_data(25.5, 60.2, 428)
    if success:
        print("✅ 写入测试数据成功")
    else:
        print("❌ 写入测试数据失败")
    
    # 查询刚写入的数据
    data = query_latest_data()
    print(f"📊 最新数据: {data}")
    # ===== 新增测试代码结束 =====if __name__ == "__main__":
    init_db()
    print("✅ SQLite数据库准备就绪")
    
    # ===== 新增测试代码开始 =====
    # 写入一条测试数据
    success = write_sensor_data(25.5, 60.2, 428)
    if success:
        print("✅ 写入测试数据成功")
    else:
        print("❌ 写入测试数据失败")
    
    # 查询刚写入的数据
    data = query_latest_data()
    print(f"📊 最新数据: {data}")
    # ===== 新增测试代码结束 =====