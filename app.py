import streamlit as st
import pandas as pd
import gspread
from gspread_dataframe import get_as_dataframe, set_with_dataframe
from google.oauth2.service_account import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaIoBaseUpload
import io
from datetime import datetime

# 1. إعدادات الصفحة الأساسية
st.set_page_config(page_title="Cairo Lab Procurement", layout="wide", page_icon="📦")

# 2. نظام التحقق من كلمة المرور (بوابة الدخول)
def check_password():
    if "authenticated" not in st.session_state:
        st.session_state["authenticated"] = False

    if not st.session_state["authenticated"]:
        st.title("🔒 نظام إدارة أوامر التوريد - كايرولاب")
        password = st.text_input("أدخل كلمة المرور للدخول إلى النظام:", type="password")
        if st.button("تسجيل الدخول"):
            # سيتم ربط هذه الكلمة بملف الـ Secrets لاحقاً
            if password == st.secrets["app_password"]:
                st.session_state["authenticated"] = True
                st.rerun()
            else:
                st.error("كلمة المرور غير صحيحة، يرجى المحاولة مرة أخرى.")
        return False
    return True

if check_password():
    # 3. الاتصال بخدمات جوجل عبر الـ API
    @st.cache_resource
    def get_gspread_client():
        # نسحب بيانات الاعتماد الآمنة من الـ Secrets
        scope = [
            "https://www.googleapis.com/auth/spreadsheets",
            "https://www.googleapis.com/auth/drive"
        ]
        creds = Credentials.from_service_account_info(st.secrets["gcp_service_account"], scopes=scope)
        client = gspread.authorize(creds)
        drive_service = build('drive', 'v3', credentials=creds)
        return client, drive_service

    try:
        gc, drive_service = get_gspread_client()
    except Exception as e:
        st.error(f"فشل الاتصال بجوجل: {e}")
        st.stop()

    # ربط ملف الشيت الرئيسي ومجلد الصور عبر المعرفات (IDs)
    SPREADSHEET_ID = st.secrets["spreadsheet_id"]
    DRIVE_FOLDER_ID = st.secrets["drive_folder_id"]

    st.title("📦 لوحة تحكم أوامر التوريد والمشتريات")
    st.write(f"مرحباً بك! التاريخ الحالي: {datetime.now().strftime('%Y-%m-%d')}")

    # 4. وظيفة رفع الصور إلى Google Drive وجلب رابطها
    def upload_image_to_drive(file_name, file_bytes, mime_type):
        file_metadata = {
            'name': file_name,
            'parents': [DRIVE_FOLDER_ID]
        }
        media = MediaIoBaseUpload(io.BytesIO(file_bytes), mimetype=mime_type, resumable=True)
        file = drive_service.files().create(body=file_metadata, media_body=media, fields='id, webViewLink').execute()
        
        # تغيير صلاحيات الصورة لتصبح مرئية لأي شخص لديه الرابط داخل التطبيق
        user_permission = {'type': 'anyone', 'role': 'reader'}
        drive_service.permissions().create(fileId=file.get('id'), body=user_permission).execute()
        
        return file.get('webViewLink')

    # 5. تصميم واجهة التبويبات بناءً على ملفاتك المرفقة
    tab1, tab2, tab3, tab4 = st.tabs([
        "📊 أوامر وحدات كايرولاب", 
        "🏪 أوامر توريد المخزن", 
        "🦅 أوامر توريد ابن سينا",
        "➕ إرفاق صورة طلب شراء"
    ])

    # فتح الشيتات وقراءة البيانات
    sh = gc.open_by_key(SPREADSHEET_ID)

    # --- التبويب الأول: وحدات كايرولاب ---
    with tab1:
        st.subheader("أوامر التوريد لوحدات كايرولاب")
        try:
            worksheet1 = sh.worksheet("وحدات كايرولاب")
            df1 = get_as_dataframe(worksheet1).dropna(how='all')
            
            # فلاتر البحث
            col1, col2 = st.columns(2)
            with col1:
                search_supplier1 = st.text_input("ابحث باسم المورد (كايرولاب):", "")
            with col2:
                unfulfilled1 = st.checkbox("عرض الأوامر غير المنفذة فقط (كايرولاب)", key="c1")
            
            if search_supplier1:
                df1 = df1[df1['المورد'].str.contains(search_supplier1, na=False)]
            if unfulfilled1:
                df1 = df1[df1['سبب عدم التوريد'].notna() & (df1['سبب عدم التوريد'] != "")]
                
            st.dataframe(df1, use_container_width=True)
        except Exception as e:
            st.info("قم بإنشاء ورقة عمل باسم 'وحدات كايرولاب' في ملف الشيت أولاً.")

    # --- التبويب الثاني: أوامر المخزن ---
    with tab2:
        st.subheader("أوامر توريد المخزن الرئيسي")
        try:
            worksheet2 = sh.worksheet("المخزن")
            df2 = get_as_dataframe(worksheet2).dropna(how='all')
            
            col1, col2 = st.columns(2)
            with col1:
                search_supplier2 = st.text_input("ابحث باسم المورد (المخزن):", "")
            with col2:
                unfulfilled2 = st.checkbox("عرض الأوامر غير المنفذة فقط (المخزن)", key="c2")
            
            if search_supplier2:
                df2 = df2[df2['المورد'].str.contains(search_supplier2, na=False)]
            if unfulfilled2:
                # في ملف المخزن الخاص بك، العمود الأخير يمثل سبب عدم التوريد
                df2 = df2[df2['Column1'].notna() & (df2['Column1'] != "")]
                
            st.dataframe(df2, use_container_width=True)
        except Exception as e:
            st.info("قم بإنشاء ورقة عمل باسم 'المخزن' في ملف الشيت أولاً.")

    # --- التبويب الثالث: ابن سينا ---
    with tab3:
        st.subheader("أوامر توريد ابن سينا")
        try:
            worksheet3 = sh.worksheet("ابن سينا")
            df3 = get_as_dataframe(worksheet3).dropna(how='all')
            
            col1, col2 = st.columns(2)
            with col1:
                search_supplier3 = st.text_input("ابحث باسم المورد (ابن سينا):", "")
            with col2:
                unfulfilled3 = st.checkbox("عرض الأوامر غير المنفذة فقط (ابن سينا)", key="c3")
            
            if search_supplier3:
                df3 = df3[df3['المورد'].str.contains(search_supplier3, na=False)]
            if unfulfilled3:
                df3 = df3[df3['سبب عدم التوريد'].notna() & (df3['سبب عدم التوريد'] != "")]
                
            st.dataframe(df3, use_container_width=True)
        except Exception as e:
            st.info("قم بإنشاء ورقة عمل باسم 'ابن سينا' في ملف الشيت أولاً.")

    # --- التبويب الرابع: استمارة رفع وإرفاق الصور ---
    with tab4:
        st.subheader("إدراج صورة طلب الشراء وتحديث البيانات تلقائياً")
        
        sheet_options = ["وحدات كايرولاب", "المخزن", "ابن سينا"]
        selected_sheet = st.selectbox("اختر الجدول المستهدف:", sheet_options)
        
        order_number = st.text_input("أدخل رقم أمر التوريد المراد ربطه بالصورة:")
        uploaded_image = st.file_uploader("اختر صورة طلب الشراء (أو التقطها بالكاميرا):", type=["png", "jpg", "jpeg"])
        
        if st.button("🚀 رفع الصورة وتحديث الجدول"):
            if not order_number:
                st.error("يرجى إدخال رقم أمر التوريد أولاً!")
            elif uploaded_image is None:
                st.error("يرجى اختيار أو التقاط صورة أولاً!")
            else:
                with st.spinner("جاري رفع الصورة إلى Google Drive وتحديث الجدول المعني..."):
                    try:
                        # 1. قراءة البيانات الحالية للجدول المختار
                        target_ws = sh.worksheet(selected_sheet)
                        df_target = get_as_dataframe(target_ws).dropna(how='all')
                        
                        # تحويل رقم الأمر إلى نص للمطابقة السليمة
                        df_target['رقم أمر التوريد'] = df_target['رقم أمر التوريد'].astype(str).str.strip().str.replace('.0', '', regex=False)
                        search_order = str(order_number).strip()
                        
                        # التأكد من وجود رقم الأمر في الشيت
                        if search_order in df_target['رقم أمر التوريد'].values:
                            # 2. رفع الصورة إلى درايف
                            file_name = f"PO_{selected_sheet}_{search_order}.jpg"
                            img_link = upload_image_to_drive(file_name, uploaded_image.getvalue(), uploaded_image.type)
                            
                            # 3. تحديث خانة رابط الصورة والتاريخ في صفوف الشيت الفعلي
                            # نبحث عن السطر المقابل في الـ API لتعديله مباشرة
                            cell = target_ws.find(search_order)
                            row_index = cell.row
                            
                            # نتأكد من وجود أعمدة للروابط والتواريخ؛ وإذا لم تكن موجودة نضيفها يدوياً بالشيت
                            # الكود يفترض وجود أعمدة إضافية في آخر الشيت لروابط الصور وتاريخ الرفع
                            # لنقم بكتابتها في خانات محددة آمنة (مثلاً العمود 10 والـ 11) أو استخدام التحديث الذكي
                            
                            # للتبسيط والتأكيد: نحدث الخلايا مباشرة في أواخر الصف المكتشف
                            # يمكنك تهيئة الشيت بإضافة عمودين في النهاية: "رابط الصورة" و "تاريخ الرفع"
                            headers = target_ws.row_values(1)
                            
                            if "رابط الصورة" not in headers:
                                target_ws.update_cell(1, len(headers) + 1, "رابط الصورة")
                                target_ws.update_cell(1, len(headers) + 2, "تاريخ الرفع")
                                headers = target_ws.row_values(1)
                            
                            img_col_idx = headers.index("رابط الصورة") + 1
                            date_col_idx = headers.index("تاريخ الرفع") + 1
                            
                            target_ws.update_cell(row_index, img_col_idx, img_link)
                            target_ws.update_cell(row_index, date_col_idx, datetime.now().strftime('%Y-%m-%d %H:%M:%S'))
                            
                            st.success(f"🎉 ممتاز! تم رفع الصورة بنجاح وربطها بأمر التوريد رقم {search_order} في جدول {selected_sheet}.")
                            st.markdown(f"[🔗 اضغط هنا لفتح الصورة في Google Drive]({img_link})")
                        else:
                            st.error(f"عذراً، لم نجد رقم أمر التوريد '{search_order}' داخل جدول '{selected_sheet}'. يرجى التأكد من الرقم.")
                    except Exception as e:
                        st.error(f"حدث خطأ أثناء التحديث: {e}")