"""
数据库种子数据 - 初始化演示商品和示例数据
运行: python seed_data.py
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from models.database import init_db, create_session
from models.product import Product, ProductCategory
from models.user import User, UserPreference


def seed():
    init_db()
    db = create_session()

    try:
        # ===== 品类初始化 =====
        categories = [
            {"name": "电子产品", "description": "手机、耳机、电脑配件等"},
            {"name": "服装鞋帽", "description": "男装、女装、鞋类、配饰"},
            {"name": "家居用品", "description": "家纺、收纳、装饰"},
            {"name": "美妆护肤", "description": "护肤、彩妆、香水"},
            {"name": "运动户外", "description": "运动装备、户外用品"},
            {"name": "箱包配饰", "description": "双肩包、手提包、钱包"},
        ]
        for cat_data in categories:
            existing = db.query(ProductCategory).filter(ProductCategory.name == cat_data["name"]).first()
            if not existing:
                db.add(ProductCategory(**cat_data))
        db.flush()  # 确保品类获得 ID

        # 获取品类ID映射
        all_cats = {c.name: c.id for c in db.query(ProductCategory).all()}

        # ===== 演示商品初始化 =====
        products = [
            # 电子产品
            {"name": "漫步者WH-700无线蓝牙耳机", "category_name": "电子产品", "brand": "漫步者", "price": 169.00, "original_price": 249.00,
             "features": ["主动降噪", "40小时续航", "蓝牙5.3", "IPX5防水"], "scenes": ["通勤", "运动", "办公"],
             "style_tags": ["简约", "科技感"], "quality_level": "standard", "stock": 500, "sales_count": 3280},

            {"name": "Sony WH-1000XM5高端降噪耳机", "category_name": "电子产品", "brand": "Sony", "price": 2299.00, "original_price": 2999.00,
             "features": ["行业顶级降噪", "30小时续航", "Hi-Res音质", "智能免摘"], "scenes": ["商务出行", "专业音乐", "办公"],
             "style_tags": ["高端", "专业", "简约"], "quality_level": "premium", "stock": 120, "sales_count": 15600},

            {"name": "罗技K380无线蓝牙键盘", "category_name": "电子产品", "brand": "罗技", "price": 139.00, "original_price": 199.00,
             "features": ["多设备切换", "2年电池寿命", "紧凑便携", "静音按键"], "scenes": ["办公", "学习", "移动办公"],
             "style_tags": ["简约", "便携"], "quality_level": "standard", "stock": 800, "sales_count": 7200},

            {"name": "小米20000mAh快充充电宝", "category_name": "电子产品", "brand": "小米", "price": 99.00, "original_price": 129.00,
             "features": ["22.5W快充", "20000mAh大容量", "双口输出", "数显电量"], "scenes": ["出行", "旅行", "应急"],
             "style_tags": ["简约", "实用"], "quality_level": "budget", "stock": 1200, "sales_count": 45000},

            # 箱包配饰
            {"name": "小米90分多功能双肩包", "category_name": "箱包配饰", "brand": "小米90分", "price": 149.00, "original_price": 199.00,
             "features": ["大容量收纳", "防泼水", "人体工学背负", "USB充电口"], "scenes": ["通勤", "旅行", "上学"],
             "style_tags": ["简约", "商务", "实用"], "quality_level": "standard", "stock": 600, "sales_count": 8900},

            {"name": "新秀丽高端商务双肩包", "category_name": "箱包配饰", "brand": "新秀丽", "price": 599.00, "original_price": 899.00,
             "features": ["真皮材质", "减负肩带", "防盗设计", "电脑隔层"], "scenes": ["商务出差", "办公通勤"],
             "style_tags": ["高端", "商务", "精致"], "quality_level": "premium", "stock": 200, "sales_count": 3400},

            {"name": "轻量运动腰包", "category_name": "箱包配饰", "brand": "Keep", "price": 49.00, "original_price": 79.00,
             "features": ["超轻设计", "防水面料", "多口袋", "反光条"], "scenes": ["跑步", "骑行", "健身"],
             "style_tags": ["运动", "实用"], "quality_level": "budget", "stock": 1000, "sales_count": 12000},

            # 服装鞋帽
            {"name": "优衣库轻薄羽绒服", "category_name": "服装鞋帽", "brand": "优衣库", "price": 399.00, "original_price": 599.00,
             "features": ["90%白鹅绒", "超轻便携", "防泼水", "多色可选"], "scenes": ["日常", "旅行", "通勤"],
             "style_tags": ["简约", "基础款", "日系"], "quality_level": "standard", "stock": 300, "sales_count": 25000},

            {"name": "李宁超轻19跑鞋", "category_name": "运动户外", "brand": "李宁", "price": 419.00, "original_price": 599.00,
             "features": ["超轻鞋身", "䨻科技中底", "透气鞋面", "防滑大底"], "scenes": ["跑步", "健身", "日常"],
             "style_tags": ["运动", "轻便", "专业"], "quality_level": "standard", "stock": 400, "sales_count": 18000},

            {"name": "戴森V15无绳吸尘器", "category_name": "家居用品", "brand": "戴森", "price": 3999.00, "original_price": 4990.00,
             "features": ["激光探测微尘", "智能吸力调节", "60分钟续航", "整机HEPA过滤"], "scenes": ["家庭清洁", "除螨"],
             "style_tags": ["高端", "科技", "现代"], "quality_level": "premium", "stock": 80, "sales_count": 9200},
        ]

        for p_data in products:
            cat_name = p_data.pop("category_name")
            p_data["category_id"] = all_cats.get(cat_name, 1)
            existing = db.query(Product).filter(Product.name == p_data["name"]).first()
            if not existing:
                db.add(Product(**p_data))

        # ===== 初始化管理员用户 =====
        from config import ADMIN_USERNAME, ADMIN_PASSWORD
        import hashlib
        existing_admin = db.query(User).filter(User.username == ADMIN_USERNAME).first()
        if not existing_admin:
            admin = User(
                username=ADMIN_USERNAME,
                password_hash=hashlib.sha256(ADMIN_PASSWORD.encode()).hexdigest(),
                role="admin",
                display_name="系统管理员",
            )
            db.add(admin)

        db.commit()
        print("种子数据初始化完成！")
        print(f"  - 商品品类: {db.query(ProductCategory).count()} 个")
        print(f"  - 演示商品: {db.query(Product).count()} 个")
        print(f"  - 管理员账号: admin / 123456")

    except Exception as e:
        db.rollback()
        print(f"种子数据初始化失败: {e}")
    finally:
        db.close()


if __name__ == "__main__":
    seed()
