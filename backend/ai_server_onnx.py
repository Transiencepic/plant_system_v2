# backend/ai_server_onnx.py
"""
植物病害检测服务 - ONNX Runtime版本
完全适配 plant_disease.onnx 模型
输入: [batch, 3, 224, 224] RGB图像
输出: [batch, 39] 39类概率
"""

from flask import Flask, request, jsonify, render_template_string
import onnxruntime as ort
import numpy as np
from PIL import Image
import io
import os
import time

app = Flask(__name__)

# ========== 配置 ==========
MODEL_PATH = "plant_disease.onnx"
INPUT_SIZE = 224  # 模型输入尺寸

# ========== 39类病害名称（从你的Plant-Disease-Detection项目获取）==========
# 注意：这是标准PlantVillage数据集的39类，如果你的模型顺序不同，需要调整
DISEASE_CLASSES = [
    "Apple___Apple_scab", "Apple___Black_rot", "Apple___Cedar_apple_rust", "Apple___healthy",
    "Blueberry___healthy", "Cherry___Powdery_mildew", "Cherry___healthy",
    "Corn___Cercospora_leaf_spot Gray_leaf_spot", "Corn___Common_rust", 
    "Corn___Northern_Leaf_Blight", "Corn___healthy", "Grape___Black_rot",
    "Grape___Esca_(Black_Measles)", "Grape___Leaf_blight_(Isariopsis_Leaf_Spot)", 
    "Grape___healthy", "Orange___Haunglongbing_(Citrus_greening)", 
    "Peach___Bacterial_spot", "Peach___healthy", "Pepper,_bell___Bacterial_spot",
    "Pepper,_bell___healthy", "Potato___Early_blight", "Potato___Late_blight",
    "Potato___healthy", "Raspberry___healthy", "Soybean___healthy",
    "Squash___Powdery_mildew", "Strawberry___Leaf_scorch", "Strawberry___healthy",
    "Tomato___Bacterial_spot", "Tomato___Early_blight", "Tomato___Late_blight",
    "Tomato___Leaf_Mold", "Tomato___Septoria_leaf_spot", 
    "Tomato___Spider_mites Two-spotted_spider_mite", "Tomato___Target_Spot",
    "Tomato___Tomato_Yellow_Leaf_Curl_Virus", "Tomato___Tomato_mosaic_virus",
    "Tomato___healthy"
]

# ========== 中文显示名称（匹配你的前端）==========
DISEASE_NAMES_CN = {
    "Apple___Apple_scab": "苹果疮痂病",
    "Apple___Black_rot": "苹果黑腐病",
    "Apple___Cedar_apple_rust": "苹果雪松锈病",
    "Apple___healthy": "健康苹果",
    "Blueberry___healthy": "健康蓝莓",
    "Cherry___Powdery_mildew": "樱桃白粉病",
    "Cherry___healthy": "健康樱桃",
    "Corn___Cercospora_leaf_spot Gray_leaf_spot": "玉米灰斑病",
    "Corn___Common_rust": "玉米普通锈病",
    "Corn___Northern_Leaf_Blight": "玉米北方叶枯病",
    "Corn___healthy": "健康玉米",
    "Grape___Black_rot": "葡萄黑腐病",
    "Grape___Esca_(Black_Measles)": "葡萄埃斯卡病",
    "Grape___Leaf_blight_(Isariopsis_Leaf_Spot)": "葡萄叶枯病",
    "Grape___healthy": "健康葡萄",
    "Orange___Haunglongbing_(Citrus_greening)": "柑橘黄龙病",
    "Peach___Bacterial_spot": "桃细菌性斑点病",
    "Peach___healthy": "健康桃",
    "Pepper,_bell___Bacterial_spot": "甜椒细菌性斑点病",
    "Pepper,_bell___healthy": "健康甜椒",
    "Potato___Early_blight": "马铃薯早疫病",
    "Potato___Late_blight": "马铃薯晚疫病",
    "Potato___healthy": "健康马铃薯",
    "Raspberry___healthy": "健康覆盆子",
    "Soybean___healthy": "健康大豆",
    "Squash___Powdery_mildew": "南瓜白粉病",
    "Strawberry___Leaf_scorch": "草莓叶灼病",
    "Strawberry___healthy": "健康草莓",
    "Tomato___Bacterial_spot": "番茄细菌性斑点病",
    "Tomato___Early_blight": "番茄早疫病",
    "Tomato___Late_blight": "番茄晚疫病",
    "Tomato___Leaf_Mold": "番茄叶霉病",
    "Tomato___Septoria_leaf_spot": "番茄斑枯病",
    "Tomato___Spider_mites Two-spotted_spider_mite": "番茄红蜘蛛",
    "Tomato___Target_Spot": "番茄靶斑病",
    "Tomato___Tomato_Yellow_Leaf_Curl_Virus": "番茄黄化曲叶病毒病",
    "Tomato___Tomato_mosaic_virus": "番茄花叶病毒病",
    "Tomato___healthy": "健康番茄"
}

# ========== 治疗方案（匹配你的前端）==========
TREATMENTS = {
    "Early_blight": "使用代森锰锌或百菌清，每隔7-10天喷施一次",
    "Late_blight": "使用霜脲氰或烯酰吗啉，每7天喷施一次",
    "Bacterial_spot": "使用铜制剂杀菌剂，及时清除病叶",
    "Powdery_mildew": "使用硫磺或多菌灵，保持通风",
    "Leaf_Mold": "使用异菌脲或百菌清，控制湿度",
    "Septoria_leaf_spot": "使用苯醚甲环唑，避免叶片潮湿",
    "Spider_mites": "使用阿维菌素，增加空气湿度",
    "Target_Spot": "使用戊唑醇，轮作非茄科作物",
    "Yellow_Leaf_Curl_Virus": "控制烟粉虱，移除病株",
    "mosaic_virus": "控制蚜虫，使用抗病品种",
    "healthy": "无需治疗",
    "default": "建议咨询农业专家或使用广谱杀菌剂"
}

# ========== 预防措施 ==========
PREVENTIONS = {
    "default": "保持通风良好，避免叶片长时间湿润，定期检查植株",
    "healthy": "保持当前养护方式",
    "virus": "控制传毒昆虫，使用防虫网"
}

def get_disease_info(disease_en):
    """根据病害英文名获取中文名、治疗方案和预防措施"""
    
    # 中文名
    disease_cn = DISEASE_NAMES_CN.get(disease_en, disease_en)
    
    # 置信度等级
    confidence = "high"  # 默认高置信度
    
    # 治疗方案
    treatment = TREATMENTS["default"]
    if "healthy" in disease_en:
        treatment = TREATMENTS["healthy"]
    elif "Early_blight" in disease_en:
        treatment = TREATMENTS["Early_blight"]
    elif "Late_blight" in disease_en:
        treatment = TREATMENTS["Late_blight"]
    elif "Bacterial_spot" in disease_en:
        treatment = TREATMENTS["Bacterial_spot"]
    elif "Powdery_mildew" in disease_en:
        treatment = TREATMENTS["Powdery_mildew"]
    elif "Leaf_Mold" in disease_en:
        treatment = TREATMENTS["Leaf_Mold"]
    elif "Septoria" in disease_en:
        treatment = TREATMENTS["Septoria_leaf_spot"]
    elif "Spider_mites" in disease_en:
        treatment = TREATMENTS["Spider_mites"]
    elif "Target_Spot" in disease_en:
        treatment = TREATMENTS["Target_Spot"]
    elif "Yellow_Leaf_Curl" in disease_en:
        treatment = TREATMENTS["Yellow_Leaf_Curl_Virus"]
    elif "mosaic" in disease_en:
        treatment = TREATMENTS["mosaic_virus"]
    
    # 预防措施
    prevention = PREVENTIONS["default"]
    if "healthy" in disease_en:
        prevention = PREVENTIONS["healthy"]
    elif "virus" in disease_en:
        prevention = PREVENTIONS["virus"]
    
    return disease_cn, confidence, treatment, prevention

# ========== 加载ONNX模型 ==========
try:
    # 限制线程数，减少树莓派内存使用
    options = ort.SessionOptions()
    options.intra_op_num_threads = 1
    options.inter_op_num_threads = 1
    
    session = ort.InferenceSession(MODEL_PATH, sess_options=options)
    print(f"✅ 成功加载模型: {MODEL_PATH}")
    print(f"模型输入: {session.get_inputs()[0].name} {session.get_inputs()[0].shape}")
    print(f"模型输出: {session.get_outputs()[0].name} {session.get_outputs()[0].shape}")
except Exception as e:
    print(f"❌ 加载模型失败: {e}")
    session = None

def preprocess_image(image_bytes):
    """预处理图片 - 适配 [batch, 3, 224, 224] 输入"""
    try:
        # 打开图片
        img = Image.open(io.BytesIO(image_bytes)).convert('RGB')
        
        # 调整大小到224x224
        img = img.resize((INPUT_SIZE, INPUT_SIZE))
        
        # 转换为numpy数组并归一化到 [0,1]
        img_array = np.array(img).astype(np.float32) / 255.0
        
        # 从 HWC (224,224,3) 转为 CHW (3,224,224)
        img_array = np.transpose(img_array, (2, 0, 1))
        
        # 添加batch维度: (1, 3, 224, 224)
        img_array = np.expand_dims(img_array, axis=0)
        
        return img_array
    except Exception as e:
        print(f"预处理失败: {e}")
        return None

@app.route('/submit', methods=['POST'])
def detect_disease():
    """病害检测接口 - 返回HTML格式（匹配你的前端解析）"""
    
    start_time = time.time()
    
    # 检查模型是否加载成功
    if session is None:
        return render_template_string("""
        <html>
        <body>
            <h1 style="color:red;">❌ 模型加载失败</h1>
            <p>请检查 plant_disease.onnx 文件是否存在</p>
        </body>
        </html>
        """), 500
    
    # 获取上传的图片
    if 'image' not in request.files:
        return render_template_string("""
        <html>
        <body>
            <h1>❌ 没有上传图片</h1>
            <p>请选择一张植物叶片图片</p>
        </body>
        </html>
        """), 400
    
    file = request.files['image']
    if file.filename == '':
        return render_template_string("""
        <html>
        <body>
            <h1>❌ 空文件名</h1>
        </body>
        </html>
        """), 400
    
    try:
        # 读取图片
        img_bytes = file.read()
        
        # 预处理
        input_data = preprocess_image(img_bytes)
        if input_data is None:
            return render_template_string("""
            <html>
            <body>
                <h1>❌ 图片处理失败</h1>
                <p>请确保上传的是有效的图片文件</p>
            </body>
            </html>
            """), 400
        
        # ONNX推理
        input_name = session.get_inputs()[0].name
        outputs = session.run(None, {input_name: input_data})
        
        # 获取预测结果
        probabilities = outputs[0][0]  # 假设输出是概率分布
        predicted_class = int(np.argmax(probabilities))
        confidence = float(probabilities[predicted_class])
        
        # 获取病害信息
        disease_en = DISEASE_CLASSES[predicted_class] if predicted_class < len(DISEASE_CLASSES) else "Unknown"
        disease_cn, conf_level, treatment, prevention = get_disease_info(disease_en)
        
        # 计算推理时间
        inference_time = int((time.time() - start_time) * 1000)
        
        # 生成HTML响应（匹配你的前端解析逻辑）
        html_response = f"""
        <html>
        <head>
            <style>
                body {{ font-family: Arial, sans-serif; padding: 20px; background: #f5f9f0; }}
                .result {{ background: white; padding: 20px; border-radius: 10px; box-shadow: 0 3px 10px rgba(0,0,0,0.1); }}
                .disease-name {{ color: #2e7d32; font-size: 24px; font-weight: bold; margin: 10px 0; }}
                .confidence {{ color: #2196f3; font-size: 18px; }}
                .treatment {{ background: #fff3cd; padding: 15px; border-radius: 5px; margin: 15px 0; }}
                .prevention {{ background: #d4edda; padding: 15px; border-radius: 5px; margin: 15px 0; }}
                .footer {{ color: #666; font-size: 12px; margin-top: 20px; }}
            </style>
        </head>
        <body>
            <div class="result">
                <h1>🔬 植物病害检测结果</h1>
                <div class="disease-name">🌿 {disease_cn}</div>
                <div class="confidence">📊 置信度: {confidence:.2%}</div>
                <div class="treatment">💊 治疗方案<br>{treatment}</div>
                <div class="prevention">🛡️ 预防措施<br>{prevention}</div>
                <div class="footer">
                    英文名称: {disease_en}<br>
                    推理时间: {inference_time}ms | 模型: ONNX
                </div>
            </div>
        </body>
        </html>
        """
        
        return html_response
        
    except Exception as e:
        error_html = f"""
        <html>
        <body>
            <h1 style="color:red;">❌ 检测失败</h1>
            <p>错误信息: {str(e)}</p>
        </body>
        </html>
        """
        return error_html, 500

@app.route('/health', methods=['GET'])
def health_check():
    """健康检查接口"""
    if session:
        return {
            "status": "ok", 
            "model": "loaded",
            "classes": len(DISEASE_CLASSES)
        }
    else:
        return {"status": "error", "model": "not loaded"}, 500

@app.route('/classes', methods=['GET'])
def get_classes():
    """获取类别列表（调试用）"""
    return {
        "count": len(DISEASE_CLASSES),
        "classes": DISEASE_CLASSES
    }

if __name__ == '__main__':
    print("=" * 60)
    print("🌱 植物病害检测服务 (ONNX版)")
    print("=" * 60)
    print(f"模型: {MODEL_PATH}")
    print(f"输入尺寸: {INPUT_SIZE}x{INPUT_SIZE}")
    print(f"类别数: {len(DISEASE_CLASSES)}")
    print(f"服务地址: http://127.0.0.1:5001")
    print(f"接口: POST /submit")
    print("=" * 60)
    print("按 Ctrl+C 停止服务")
    print("=" * 60)
    
    app.run(host='0.0.0.0', port=5001, debug=False, threaded=False)