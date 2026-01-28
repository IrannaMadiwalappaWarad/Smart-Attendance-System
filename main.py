import streamlit as st
import pandas as pd
import os
import cv2
import numpy as np
import pickle
import time
import csv
from datetime import datetime, timedelta
from sklearn.neighbors import KNeighborsClassifier
from streamlit_autorefresh import st_autorefresh
import io
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.mime.base import MIMEBase
from email import encoders
import pywhatkit as pwk

# -------------------- CONFIG --------------------
st.set_page_config(layout="wide", page_title="Smart Attendance System")
BG_IMG = "data/BACK.png"
ATT_DIR = "Attendance"
os.makedirs(ATT_DIR, exist_ok=True)

faces_file = "data/faces_data.pkl"
labels_file = "data/labels.pkl"

# Default HOD contacts
HOD_EMAIL = "XXXXXXXXX"
SENDER_EMAIL = "XXXXXXXXXXX"
SENDER_PASSWORD = "XXXXXXXXXX"
HOD_WHATSAPP = "+91YYYYYYYYY"

# -------------------- PERIODS --------------------
PERIODS = {
    "1st Period": ("09:00", "09:50"),
    "2nd Period": ("09:50", "10:40"),
    "Tea Break" : ("10:40", "11:00"),
    "3rd Period": ("11:00", "11:50"),
    "4th Period": ("11:50", "12:40"),
    "Lunch Break": ("12:40", "13:40"),
    "5th Period": ("13:40", "14:30"),
    "6th Period": ("14:30", "15:20"),
    "Short Break": ("15:20", "15:30"),
    "7th Period": ("15:30", "16:40")
}

def get_current_period():
    try:
        now = datetime.now().strftime("%H:%M")
        for period, (start, end) in PERIODS.items():
            if start <= now <= end:
                return period
        return "Outside Class Hours"
    except Exception:
        return "Error in Period Detection"

# ==================================================
#   SAFE UTILITIES
# ==================================================
def safe_load_pickle(file_path, default=None):
    try:
        if os.path.exists(file_path):
            with open(file_path, "rb") as f:
                return pickle.load(f)
    except Exception as e:
        st.error(f"❌ Error loading {file_path}: {e}")
    return default

def safe_save_pickle(file_path, data):
    try:
        with open(file_path, "wb") as f:
            pickle.dump(data, f)
    except Exception as e:
        st.error(f"❌ Error saving {file_path}: {e}")

def safe_camera_open(index=0):
    try:
        cam = cv2.VideoCapture(index)
        if not cam.isOpened():
            st.error("❌ Unable to access webcam.")
            return None
        return cam
    except Exception as e:
        st.error(f"❌ Camera error: {e}")
        return None

def send_email(csv_data, date_str):
    try:
        msg = MIMEMultipart()
        msg['From'] = SENDER_EMAIL
        msg['To'] = HOD_EMAIL
        msg['Subject'] = f"HOD Attendance Report - {date_str}"
        msg.attach(MIMEText("Please find attached the attendance report.", 'plain'))

        part = MIMEBase('application', 'octet-stream')
        part.set_payload(csv_data.getvalue())
        encoders.encode_base64(part)
        part.add_header('Content-Disposition', f'attachment; filename=HOD_Report_{date_str}.csv')
        msg.attach(part)

        server = smtplib.SMTP('smtp.gmail.com', 587)
        server.starttls()
        server.login(SENDER_EMAIL, SENDER_PASSWORD)
        server.send_message(msg)
        server.quit()

        st.success("✅ Attendance report sent to HOD email successfully!")
    except Exception as e:
        st.error(f"❌ Email failed: {e}")

def send_whatsapp(date_str):
    try:
        now = datetime.now() + timedelta(minutes=1)
        pwk.sendwhatmsg(HOD_WHATSAPP,
                        f"Attendance Report for {date_str} is ready. Please check your email or system.",
                        now.hour, now.minute)
        st.success("✅ WhatsApp message scheduled to HOD!")
    except Exception as e:
        st.error(f"❌ WhatsApp failed: {e}")

# -------------------- STYLING --------------------
st.markdown(
    f"""
    <style>
    .stApp {{
        background-image: url("{BG_IMG}");
        background-size: cover;
        background-position: center;
        background-repeat: no-repeat;
        font-family: 'Poppins', sans-serif;
        overflow-x: hidden;
    }}

    /* Glass Gradient Overlay */
    .overlay {{
        position: absolute;
        top: 0; left: 0;
        width: 100%;
        height: 100%;
        background: linear-gradient(120deg, rgba(255,0,204,0.08), rgba(51,51,255,0.08), rgba(0,255,255,0.08));
        background-size: 300% 300%;
        animation: moveGradient 20s ease infinite;
        backdrop-filter: blur(12px);
        z-index: 1;
        border-radius: 25px;
    }}

    @keyframes moveGradient {{
        0% {{ background-position: 0% 50%; }}
        50% {{ background-position: 100% 50%; }}
        100% {{ background-position: 0% 50%; }}
    }}

    /* HERO TITLE */
    .main-title {{
        font-size: 6em;
        font-weight: 900;
        text-transform: uppercase;
        background: linear-gradient(90deg, #ff00cc, #3333ff, #00ffff);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        letter-spacing: 4px;
        margin-bottom: 20px;
        text-shadow: 0px 0px 40px rgba(255,255,255,0.7),
                     0px 0px 80px rgba(153,51,255,0.8);
        animation: shine 6s infinite linear, pulse 4s ease-in-out infinite;
        position: relative;
        z-index: 5;
    }}

    @keyframes shine {{
        0% {{ background-position: 0% 50%; }}
        50% {{ background-position: 100% 50%; }}
        100% {{ background-position: 0% 50%; }}
    }}

    @keyframes pulse {{
        0%, 100% {{ transform: scale(1); }}
        50% {{ transform: scale(1.05); }}
    }}

    /* SUBTITLE */
    .sub-heading {{
        font-size: 2em;
        font-weight: 600;
        color:hsla(349, 100%, 58%, 1);
        margin-bottom: 10px;
        letter-spacing: 2px;
        border-right: 3px solid #fff;
        white-space: nowrap;
        overflow: hidden;
        width: 0;
        animation: typing 5s steps(30) forwards, blink 0.7s infinite, fadeIn 7s forwards;
        z-index: 5;
        position: relative;
    }}

    @keyframes typing {{
        from {{ width: 0; }}
        to {{ width: 100%; }}
    }}

    @keyframes blink {{
        50% {{ border-color: transparent; }}
    }}

    @keyframes fadeIn {{
        0% {{ opacity: 0; }}
        100% {{ opacity: 1; }}
    }}

    /* TAGLINE */
    .tagline {{
        font-size: 1.3em;
        color: rgb(255, 0, 0);
        font-style: italic;
        margin-top: 8px;
        z-index: 5;
        position: relative;
        animation: fadeIn 6s ease forwards;
    }}

    /* FLOATING HOLOGRAPHIC TEXT */
    .floating-text {{
        position: absolute;
        color: rgba(255,255,255,0.1);
        font-weight: 900;
        font-size: 6em;
        white-space: nowrap;
        text-shadow: 0 0 50px rgba(0,255,255,0.3);
        animation: floatText linear infinite;
        z-index: 0;
        transform: perspective(1500px) translateZ(-400px);
        filter: blur(2px);
        pointer-events: none;
    }}

    @keyframes floatText {{
        0% {{ transform: translateY(0) translateX(0) rotate(0deg) scale(1); opacity: 0; }}
        20% {{ opacity: 0.3; }}
        50% {{ transform: translateY(-200px) translateX(100px) rotate(30deg) scale(1.1); opacity: 0.5; }}
        100% {{ transform: translateY(-400px) translateX(-150px) rotate(-30deg) scale(0.9); opacity: 0; }}
    }}

    /* SPARKLES */
    .sparkle {{
        position: absolute;
        font-size: 22px;
        color: #fff;
        text-shadow: 0 0 12px #fff, 0 0 24px #ffd700, 0 0 50px #ff69b4;
        pointer-events: none;
        opacity: 0;
        animation: sparkleFloat 6s ease-out infinite;
        z-index: 2;
    }}

    @keyframes sparkleFloat {{
        0% {{ transform: scale(0.5) translateY(0); opacity: 0; }}
        20% {{ opacity: 1; }}
        50% {{ transform: scale(1.3) translateY(-30px); opacity: 0.9; }}
        100% {{ transform: scale(0.6) translateY(-60px); opacity: 0; }}
    }}
    <!-- Floating Background Text -->
        <div class='floating-text' style='top: 70%; left: 10%; animation-duration: 28s;'>Automation</div>
        <div class='floating-text' style='top: 50%; left: 80%; animation-duration: 32s;'>Innovation</div>
        <div class='floating-text' style='top: 85%; left: 40%; animation-duration: 26s;'>Smart Data</div>
        <div class='floating-text' style='top: 20%; left: 30%; animation-duration: 30s;'>Future Ready</div>
        <div class='floating-text' style='top: 40%; left: 60%; animation-duration: 35s;'>AI Powered</div>

        <!-- Sparkles -->
        <div class='sparkle' style='top: 10%; left: 30%; animation-delay: 0s;'>✨</div>
        <div class='sparkle' style='top: 5%; left: 60%; animation-delay: 0.5s;'>✨</div>
        <div class='sparkle' style='top: 20%; left: 50%; animation-delay: 1s;'>✨</div>
        <div class='sparkle' style='top: 15%; left: 40%; animation-delay: 1.5s;'>✨</div>
        <div class='sparkle' style='top: 8%; left: 70%; animation-delay: 2s;'>✨</div>
        <div class='sparkle' style='top: 25%; left: 20%; animation-delay: 2.5s;'>✨</div>
    .stTitle {{
        font-size: 3.5em !important;
        font-weight: 900 !important;
        background: linear-gradient(90deg, #ff00cc, #3333ff, #00ffff);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        text-shadow: 0px 0px 20px rgba(255,255,255,0.5), 0px 0px 40px rgba(153,51,255,0.6);
        margin-bottom: 10px;
        letter-spacing: 2px;
        animation: shine 6s linear infinite, pulse 4s ease-in-out infinite;
    }}

    @keyframes shine {{
        0% {{ background-position: 0% 50%; }}
        50% {{ background-position: 100% 50%; }}
        100% {{ background-position: 0% 50%; }}
    }}

    @keyframes pulse {{
        0%,100% {{ transform: scale(1); }}
        50% {{ transform: scale(1.05); }}
    }}

    /* Subtitle */
    h4 {{
        font-size: 1.5em !important;
        font-weight: 600 !important;
        background: linear-gradient(to right, #6a0dad, #9932cc);
        -webkit-background-clip: text;
        color: transparent;
        margin-left: 70px;
        margin-top: 0px;
        letter-spacing: 1px;
        text-shadow: 0 0 6px rgba(255,255,255,0.3);
    }}

    /* Info box */
    .stAlert {{
        font-size: 1em !important;
        font-weight: 500 !important;
        border-left: 6px solid #6a0dad;
        box-shadow: 0 0 15px rgba(0,0,0,0.15);
        background: rgba(255,255,255,0.1);
        color: #fff;
    }}

    /* Bottom Layer */
    .bottom-layer {{
        background: linear-gradient(to right, #800080, #d8bfd8);
        color: white;
        padding: 12px;
        text-align:center;
        font-size: 13px;
        border-radius: 15px;
        margin-top: 20px;
        box-shadow: 0 5px 20px rgba(0,0,0,0.3);
        font-weight: bold;
        backdrop-filter: blur(5px);
        animation: bottomGlow 5s ease-in-out infinite;
    }}

    @keyframes bottomGlow {{
        0% {{ box-shadow: 0 5px 20px rgba(102,0,153,0.4); }}
        50% {{ box-shadow: 0 10px 30px rgba(153,0,204,0.5); }}
        100% {{ box-shadow: 0 5px 20px rgba(102,0,153,0.4); }}
    }}

    /* Cards */
    .card {{
        background-color: rgba(102,0,153,0.2);
        padding: 15px;
        margin: 5px;
        border-radius: 15px;
        box-shadow: 3px 3px 12px rgba(0,0,0,0.3);
        font-weight: bold;
        transition: transform 0.2s, background-color 0.3s;
    }}
    .card:hover {{
        transform: scale(1.03);
        background-color: rgba(102,0,153,0.35);
    }}
    .present {{background-color: rgba(102,0,153,0.25);}}
    .absent {{background-color: rgba(255,102,102,0.25);}}

    /* Last Login */
    .last-login {{
        position: absolute;
        right: 20px;
        top: 15px;
        background-color: rgba(255,255,255,0.9);
        padding:6px 16px;
        border-radius:14px;
        font-weight: 600;
        color:#6a0dad;
        box-shadow: 0 4px 12px rgba(0,0,0,0.25);
        backdrop-filter: blur(4px);
    }}
    </style>
    """, unsafe_allow_html=True
)
# -------------------- TOP LAYER --------------------
st.markdown(
    f"""
    <div class='top-layer'>
        <h1 class='main-title'>Smart Attendance System</h1>
        <p class='sub-heading'>Fast • Secure • Automated</p>
        <p class='tagline'>Empowering classrooms with intelligence ✨</p>
        <div class='last-login'>Last Logged In: {datetime.now().strftime('%H:%M:%S')}</div>

    </div>
    """, unsafe_allow_html=True
)

st.title("📋Smart Attendance Dashboard")
st.markdown(
    """
    <h4 style="
    background: linear-gradient(to right, #6a0dad, #9932cc);
    -webkit-background-clip: text;
    color: transparent;
    font-weight: 600;
    margin-left: 70px;
    margin-top: 0px;">
    A step towards digital transformation in Education.
    </h4>
    """, unsafe_allow_html=True
)

st.info("Attendance updates automatically every 2 minutes.")
st_autorefresh(interval=120000, limit=None, key="refresh")

# ==================================================
#   SECTION: WEBCAM CONTROLS
# ==================================================
st.subheader("🎥 Webcam Controls")
col1, col2 = st.columns(2)

# ---------------- ADD STUDENT ----------------
with col1:
    st.markdown("#### ➕ Add Student Faces")
    name = st.text_input("Enter Student Name")
    usn = st.text_input("Enter USN (e.g., 4AL24CS099)")
    year = st.selectbox("Year", [1,2,3,4])
    sem = st.selectbox("Semester", list(range(1,9)))
    sec = st.selectbox("Section", ["A","B","C","D"])

if st.button("📷 Start Face Capture"):
    try:
        facedetect = cv2.CascadeClassifier("haarcascade_frontalface_default.xml")
        video = safe_camera_open(0)
        if not video: st.stop()

        faces_data = []
        i = 0
        while True:
            ret, frame = video.read()
            if not ret: break
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            faces = facedetect.detectMultiScale(gray, 1.3, 5)
            for (x,y,w,h) in faces:
                crop_img = frame[y:y+h, x:x+w]
                gray_face = cv2.cvtColor(crop_img, cv2.COLOR_BGR2GRAY)
                resized_img = cv2.resize(gray_face, (50,50))
                if len(faces_data) < 100 and i % 10 == 0:
                    faces_data.append(resized_img.flatten())
                i += 1
                cv2.putText(frame, f"Collected: {len(faces_data)}", (10,30),
                            cv2.FONT_HERSHEY_COMPLEX, 1, (0,0,255), 2)
                cv2.rectangle(frame, (x,y), (x+w,y+h), (0,255,0), 2)
            cv2.imshow("Add Faces", frame)
            if cv2.waitKey(1) & 0xFF == ord("q") or len(faces_data) == 100:
                break
        video.release()
        cv2.destroyAllWindows()

        faces_data = np.array(faces_data)
        all_faces = safe_load_pickle(faces_file, np.empty((0,2500)))
        all_faces = np.vstack([all_faces, faces_data])
        safe_save_pickle(faces_file, all_faces)

        label_entry = f"{name}|{usn}|{year}|{sem}|{sec}"
        labels = [label_entry]*len(faces_data)
        all_labels = safe_load_pickle(labels_file, [])
        all_labels += labels
        safe_save_pickle(labels_file, all_labels)

        st.success(f"✅ Face data for {name} saved successfully!")
    except Exception as e:
        st.error(f"❌ Face capture failed: {e}")


# ---------------- START ATTENDANCE ----------------
with col2:
    st.markdown("#### 🟢 Start Attendance...")
    if st.button("🚀 Launch Attendance"):
        try:
            FACES = safe_load_pickle(faces_file, np.empty((0,2500)))
            FACES = np.array([row for row in FACES if row.shape[0] == 2500])
            LABELS = safe_load_pickle(labels_file, None)
            if FACES is None or LABELS is None:
                st.error("❌ Run face capture first!")
                st.stop()

            if len(FACES)!=len(LABELS):
                min_len=min(len(FACES),len(LABELS))
                FACES, LABELS = FACES[:min_len], LABELS[:min_len]

            knn = KNeighborsClassifier(n_neighbors=5)
            knn.fit(FACES, LABELS)

            video = safe_camera_open(0)
            if not video: st.stop()

            facedetect = cv2.CascadeClassifier("haarcascade_frontalface_default.xml")
            logged_names = set()
            current_period = get_current_period()

            # Define attendance file here for auto-absent marking
            ts = time.time()
            date = datetime.fromtimestamp(ts).strftime("%d-%m-%Y")
            att_file = os.path.join(ATT_DIR, f"Attendance_{date}.csv")

            while True:
                try:
                    ret, frame = video.read()
                    if not ret: break
                    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
                    faces = facedetect.detectMultiScale(gray, 1.3, 5)
                    for (x,y,w,h) in faces:
                        crop_img = frame[y:y+h, x:x+w]
                        gray_face = cv2.cvtColor(crop_img, cv2.COLOR_BGR2GRAY)  # grayscale fix
                        resized_img = cv2.resize(gray_face,(50,50)).flatten().reshape(1,-1)
                        output = knn.predict(resized_img)[0]
                        try: name,usn,year,sem,sec=output.split("|")
                        except: name,usn,year,sem,sec=output,"","","",""
                        timestamp=datetime.fromtimestamp(time.time()).strftime("%H:%M:%S")

                        if output not in logged_names:
                            logged_names.add(output)
                            mode="a" if os.path.exists(att_file) else "w"
                            with open(att_file,mode,newline="") as f:
                                writer=csv.writer(f)
                                if mode=="w":
                                    writer.writerow(["NAME","USN","YEAR","SEMESTER","SECTION","TIME","PERIOD","STATUS"])
                                writer.writerow([name,usn,year,sem,sec,timestamp,current_period,"Present"])

                        cv2.rectangle(frame,(x,y),(x+w,y+h),(0,255,0),2)
                        cv2.putText(frame,name,(x,y-10),cv2.FONT_HERSHEY_SIMPLEX,0.7,(0,255,0),2)

                    cv2.imshow("Attendance",frame)
                    if cv2.waitKey(1)&0xFF==ord("q"): break
                except Exception as e:
                    st.error(f"❌ Error during attendance: {e}")
                    break

            video.release()
            cv2.destroyAllWindows()
            st.success("✅ Attendance completed!")

            # ---------------- AUTO MARK ABSENT ----------------
            try:
                df_all_students = []
                all_labels = safe_load_pickle(labels_file, [])
                for label in set(all_labels):
                    try:
                        n, u, y, s, sec = label.split("|")
                    except:
                        n,u,y,s,sec = label,"","","",""
                    df_all_students.append([n,u,y,s,sec])
                if df_all_students and os.path.exists(att_file):
                    df_att = pd.read_csv(att_file)
                    present_usns = set(df_att['USN'])
                    with open(att_file,"a",newline="") as f:
                        writer = csv.writer(f)
                        for n,u,y,s,sec in df_all_students:
                            if u not in present_usns:
                                writer.writerow([n,u,y,s,sec,"--",current_period,"Absent"])
            except Exception as e:
                st.error(f"❌ Auto absent marking failed: {e}")

        except Exception as e:
            st.error(f"❌ Attendance process failed: {e}")

# ==================================================
#   DASHBOARD DISPLAY & REPORT
# ==================================================
selected_date = st.date_input("Select Date", datetime.now())
att_file = os.path.join(ATT_DIR, f"Attendance_{selected_date.strftime('%d-%m-%Y')}.csv")

if os.path.exists(att_file):
    df=pd.read_csv(att_file,on_bad_lines='skip')
    if 'PERIOD' not in df.columns: df['PERIOD']="Period 1"
    if 'STATUS' not in df.columns: df['STATUS']="Present"

    st.subheader("🔎 Filter Attendance")
    year_filter=st.selectbox("Year",["All"]+sorted(df['YEAR'].unique()))
    sem_filter=st.selectbox("Semester",["All"]+sorted(df['SEMESTER'].unique()))
    sec_filter=st.selectbox("Section",["All"]+sorted(df['SECTION'].unique()))
    period_filter=st.selectbox("Period",["All"]+sorted(df['PERIOD'].unique()))
    search_name=st.text_input("Search Name/USN")

    filtered_df=df.copy()
    if year_filter!="All": filtered_df=filtered_df[filtered_df['YEAR']==year_filter]
    if sem_filter!="All": filtered_df=filtered_df[filtered_df['SEMESTER']==sem_filter]
    if sec_filter!="All": filtered_df=filtered_df[filtered_df['SECTION']==sec_filter]
    if period_filter!="All": filtered_df=filtered_df[filtered_df['PERIOD']==period_filter]
    if search_name:
        filtered_df=filtered_df[filtered_df['NAME'].str.contains(search_name,case=False)|filtered_df['USN'].str.contains(search_name,case=False)]
    filtered_df=filtered_df.sort_values(by='TIME',ascending=False)

    st.subheader("🟢 Real-Time Attendance")
    for _,row in filtered_df.iterrows():
        color_class="present" if row['STATUS']=="Present" else "absent"
        st.markdown(
            f"""
            <div class='card {color_class}'>
            <b>{row['NAME']}</b> | {row['USN']}<br>
            Year: {row['YEAR']} | Semester: {row['SEMESTER']} | Section: {row['SECTION']}<br>
            Period: {row['PERIOD']} | Status: {row['STATUS']}<br>
            Time: {row['TIME']}
            </div>
            """,unsafe_allow_html=True)

    # --- HOD Report Functions ---
    def send_email(csv_data, date_str):
        try:
            msg = MIMEMultipart()
            msg['From'] = SENDER_EMAIL
            msg['To'] = HOD_EMAIL
            msg['Subject'] = f"HOD Attendance Report - {date_str}"

            # Body
            msg.attach(MIMEText("Please find attached the attendance report.", 'plain'))

            # Attachment
            part = MIMEBase('application', 'octet-stream')
            part.set_payload(csv_data.getvalue())
            encoders.encode_base64(part)
            part.add_header(
                'Content-Disposition',
                f'attachment; filename=HOD_Report_{date_str}.csv'
            )
            msg.attach(part)

            # Send
            server = smtplib.SMTP('irannawarad12@gmail.com', 587)
            server.starttls()
            server.login(SENDER_EMAIL, SENDER_PASSWORD)
            server.send_message(msg)
            server.quit()

            return True  # ✅ success

        except Exception as e:
            import logging
            logging.basicConfig(filename="app_errors.log", level=logging.ERROR)
            logging.exception("Email sending failed")
            return False  # ❌ failed

        
    def send_whatsapp(date_str):
        try:
            now=datetime.now()+timedelta(minutes=1)
            pwk.sendwhatmsg(HOD_WHATSAPP,f"Attendance Report for {date_str} is ready. Please check your email or system.",now.hour,now.minute)
            st.success("✅ WhatsApp message scheduled to HOD!")
        except Exception as e: st.error(f"❌ WhatsApp failed: {e}")

    with st.expander("📝 HOD Report & App Features"):
        col1,col2,col3,col4=st.columns(4)
        with col1: 
            if st.button("🖨 Print Report"): st.write("Press Ctrl+P in browser to print the page.")
        with col2:
            st.download_button("💾 Download CSV",data=filtered_df.to_csv(index=False),
                               file_name=f"HOD_Report_{selected_date.strftime('%d-%m-%Y')}.csv",mime="text/csv")
        with col3:
            if st.button("📧 Send to HOD Email"):
                csv_buffer=io.StringIO(); filtered_df.to_csv(csv_buffer,index=False)
                send_email(csv_buffer,selected_date.strftime('%d-%m-%Y'))
                if send_email(csv_buffer, selected_date.strftime('%d-%m-%Y')):
                    st.success("✅ Attendance report sent to HOD email successfully!")
                else:
                    st.error("Email could not be sent. Please try again later.")
        with col4:
            if st.button("💬 Send to HOD WhatsApp"): send_whatsapp(selected_date.strftime('%d-%m-%Y'))
        st.markdown("<ul><li>About App: Smart Attendance System</li><li>Developers: Iranna & Manish</li><li>Tools: Python, OpenCV, Streamlit, Pandas, KNN</li><li>Refresh: Updates attendance every 2 minutes</li><li>Rate this App: ⭐⭐⭐⭐⭐</li></ul>",unsafe_allow_html=True)
else:
    st.warning(f"No attendance file found for {selected_date.strftime('%d-%m-%Y')}. Run attendance first!")

# ==================================================
#   SECTION D: REPORTS & LOGS
# ==================================================
st.subheader("📂 Reports & Logs")
tabs = st.tabs(["📊 Summary", "🧑‍🎓 Student List", "📅 Attendance Logs", "⚙️ Admin Tools"])

# --- TAB 1: SUMMARY ---
with tabs[0]:
    total_students = 0
    if os.path.exists(labels_file):
        with open(labels_file, "rb") as f:
            all_labels = pickle.load(f)
            total_students = len(set(all_labels))
    today_count = len(df) if os.path.exists(att_file) else 0
    st.metric("👨‍🎓 Total Registered Students", total_students)
    st.metric("✅ Today's Attendance", today_count)

# --- TAB 2: STUDENT LIST ---
with tabs[1]:
    if os.path.exists(labels_file):
        with open(labels_file, "rb") as f:
            all_labels = pickle.load(f)
        unique_students = sorted(set(all_labels))
        st.write(f"Total Registered: {len(unique_students)}")
        for entry in unique_students:
            try:
                name, usn, year, sem, sec = entry.split("|")
            except:
                name, usn, year, sem, sec = entry, "", "", "", ""
            st.markdown(
                f"""
                <div class='card'>
                <b>{name}</b> | {usn}<br>
                Year: {year} | Semester: {sem} | Section: {sec}
                </div>
                """,
                unsafe_allow_html=True,
            )
    else:
        st.warning("⚠ No students registered yet. Please add faces.")

# --- TAB 3: ATTENDANCE LOGS ---
with tabs[2]:
    log_files = sorted([f for f in os.listdir(ATT_DIR) if f.endswith(".csv")])
    if log_files:
        log_choice = st.selectbox("Select Attendance File", log_files)
        log_path = os.path.join(ATT_DIR, log_choice)
        log_df = pd.read_csv(log_path, on_bad_lines="skip")
        if 'PERIOD' not in log_df.columns: log_df['PERIOD']="Period 1"
        if 'STATUS' not in log_df.columns: log_df['STATUS']="Present"

        st.dataframe(log_df, width=1200)  # ✅ Only one dataframe display

        st.download_button("⬇ Download Log", log_df.to_csv(index=False),
                           file_name=log_choice, mime="text/csv")
    else:
        st.info("No attendance logs available yet.")

# --- TAB 4: ADMIN TOOLS ---
with tabs[3]:
    if st.button("🗑 Clear All Data (Faces & Labels)"):
        try:
            if os.path.exists(faces_file): os.remove(faces_file)
            if os.path.exists(labels_file): os.remove(labels_file)
            st.success("✅ Faces & Labels cleared successfully!")
        except Exception as e:
            st.error(f"❌ Error: {e}")

    if st.button("🗑 Clear All Attendance Logs"):
        try:
            for f in os.listdir(ATT_DIR):
                os.remove(os.path.join(ATT_DIR, f))
            st.success("✅ All attendance logs cleared!")
        except Exception as e:
            st.error(f"❌ Error: {e}")

# -------------------- FOOTER --------------------
st.markdown("<div class='bottom-layer'>A Visionary Mini Project by Iranna Warad and Manish |Team CodeX | © 2025 | All Rights Reserved </div>",unsafe_allow_html=True)
