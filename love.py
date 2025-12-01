import streamlit as st
import google.generativeai as genai
import time
import re

# --- 0. 페이지 상태 및 데이터 초기화 (문법 오류 수정 완료) ---
# step: 1(인트로), 2(나이/성별), 3(기능), 4(페르소나), 5(입력), 6(분석), 7(답장 전략)
if 'step' not in st.session_state: st.session_state.step = 1

# [✅ 문법 수정된 부분]
if 'selected_gender' not in st.session_state: st.session_state.selected_gender = None
if 'selected_age' not in st.session_state: st.session_state.selected_age = None
if 'selected_mode' not in st.session_state: st.session_state.selected_mode = None
if 'selected_persona' not in st.session_state: st.session_state.selected_persona = None
if 'input_data' not in st.session_state: st.session_state.input_data = ""
if 'result_score' not in st.session_state: st.session_state.result_score = None
if 'result_comment' not in st.session_state: st.session_state.result_comment = None # <- 수정 완료
if 'response_options' not in st.session_state: st.session_state.response_options = [] # <- 수정 완료


# --- 1. API 설정 ---
try: genai.configure(api_key=st.secrets["GOOGLE_API_KEY"])
except: pass

# --- 2. AI 설정 및 함수 (파싱 로직 대폭 강화) ---
# Helper function to extract content based on fixed labels
def extract_label_content(text, start_label, end_label):
    match = re.search(rf'{re.escape(start_label)}\s*(.+?)\s*{re.escape(end_label)}', text, re.DOTALL)
    return match.group(1).strip() if match else f'파싱 오류: {start_label} 누락'

def get_ai_response(mode, user_input, persona, gender, age):
    try:
        model = genai.GenerativeModel('gemini-2.5-flash')
    except Exception as e:
        return 0, "AI 모델 로드 실패. API 설정을 확인하세요.", []
    
    # 페르소나 및 컨텍스트 정의 (생략)
    user_context = f"사용자는 {age}의 {gender}입니다. 이 컨텍스트에 맞춰 조언의 수준을 완전히 다르게 설정해야 합니다."
    system_instruction = f"""
    {user_context}
    당신은 '{persona}'입니다. 당신의 말투를 극단적으로 유지하며, 감정과 논리를 적절히 섞어 답변하세요. 
    답변은 항상 두 부분으로 나뉩니다.
    """
    
    # [⭐ NEW PROMPT FORMAT: 태그 단순화 및 강조 ⭐]
    response_request = ""
    if mode != "judge":
        response_request = """
        [답변 분석 후, 반드시 다음 규칙에 따라 '복붙할 답장 전략 3가지'를 생성해야 합니다.]
        1. 답장 전략은 반드시 '---START_OPTIONS---' 태그 뒤에 시작해야 합니다.
        2. 각 옵션은 반드시 '## 옵션 N:'으로 시작해야 합니다 (N=1, 2, 3).
        3. 각 옵션은 다음 세 가지 정보를 포함해야 합니다 (태그를 정확히 사용해야 함):
           - 카톡 문구: [MSG_START] 실제 복붙할 카톡 메시지 [MSG_MESSAGE_END]
           - 사용 의도: [INTENT_START] 이 답장을 언제/왜 사용해야 하는지 [INTENT_END]
           - 예상 반응: [REACTION_START] 상대방이 보일 후폭풍 또는 긍정적/부정적 반응 [REACTION_END]
        """
        
    prompt = f"""
    {system_instruction}
    [상황: {mode}]
    사용자 입력: "{user_input}"
    당신의 말투로 분석 및 판결해주세요.
    1. 결과 수치(확률/과실비율)를 0~100 사이의 숫자로만 맨 첫 줄에 적으세요 (예: 85)
    2. 그 다음 줄부터 당신의 말투로 상세 분석을 해주세요.
    {response_request}
    """
    
    # AI에게 질문하고 결과 파싱 (파싱 로직 강화)
    try:
        response = model.generate_content(prompt)
        text = response.text.strip()
        
        # 1. 분석 내용과 옵션 부분 분리
        if '---START_OPTIONS---' in text:
            analysis, options_raw = text.split('---START_OPTIONS---', 1)
        else:
            analysis = text
            options_raw = ""
            
        # 2. 분석 내용에서 스코어와 코멘트 파싱 (기존과 동일)
        lines = analysis.split('\n')
        try:
            score = int(lines[0].strip().replace('%', ''))
            comment = '\n'.join(lines[1:])
        except:
            score = 50 
            comment = analysis
        
        # 3. 옵션 부분 파싱 (⭐ NEW ROBUST TAG LOGIC ⭐)
        options = []
        raw_options = re.split(r'## 옵션 \d+:\s*', options_raw.strip())[1:]
        
        for raw_opt in raw_options:
            data = {}
            # 태그를 기준으로 콘텐츠를 정확하게 추출
            data['message'] = extract_label_content(raw_opt, '[MSG_START]', '[MSG_MESSAGE_END]')
            data['intent'] = extract_label_content(raw_opt, '[INTENT_START]', '[INTENT_END]')
            data['reaction'] = extract_label_content(raw_opt, '[REACTION_START]', '[REACTION_END]')
            
            # 메시지 파싱이 성공했을 때만 리스트에 추가
            if '파싱 오류: [MSG_START] 누락' not in data['message']:
                 options.append(data)
            
        return score, comment, options
    except Exception as e:
        st.error(f"AI 호출 오류. 잠시 후 다시 시도해주세요. (에러: {e})")
        return 0, "네트워크 또는 API 키 문제로 AI가 답변할 수 없습니다.", []

# --- 3. 화면 디자인 및 공통 함수 (생략) ---
st.set_page_config(page_title="너 T발 씨야? (Toss Style)", page_icon="💔")

st.markdown("""
    <style>
    .main-title { font-size: 3.5rem; font-weight: 900; color: #FF4B4B; text-align: center; margin-top: 50px; }
    .stButton>button { width: 100%; font-size: 1.2rem; font-weight: bold; background-color: #FF4B4B; color: white; border-radius: 10px; height: 60px; margin-top: 20px; }
    .stButton>button:hover { background-color: #E63946; } 
    .chat-box { padding: 25px; border-radius: 12px; background-color: #fcebeb; border: 2px solid #FF4B4B; margin-top: 15px; font-size: 1.1rem; }
    .stMetric > div:nth-child(2) { font-size: 2.5em !important; font-weight: 900; color: #FF4B4B; }
    .option-box { padding: 15px; margin-top: 15px; border: 3px solid #FF4B4B; border-radius: 10px; background-color: #fffafa; }
    .option-title { font-weight: bold; font-size: 1.1rem; margin-bottom: 5px; color: #FF4B4B; }
    </style>
""", unsafe_allow_html=True)

# 뒤로가기 버튼 공통 함수
def back_button(target_step):
    if st.button("⏪ 뒤로"):
        st.session_state.step = target_step
        st.rerun()

# --- 4. 단계별 로직 구현 (7단계) ---

st.markdown('<div class="main-title">너 T발 씨야? 💔</div>', unsafe_allow_html=True)
st.markdown('<h3 style="text-align: center;">AI 연애 참견소</h3>', unsafe_allow_html=True)
st.markdown("---")

# STEP 1: 인트로 페이지
if st.session_state.step == 1:
    st.markdown("<h3>✅ 시작하기</h3>", unsafe_allow_html=True)
    st.markdown('<p style="font-size: 1.2rem;">AI가 당신의 썸, 연애, 이별을 <br>가장 매운맛으로 판결합니다.<br>이젠 답장까지 직접 만들어드립니다!</p>', unsafe_allow_html=True)
    st.markdown('<h1 style="text-align: center;">😡 T도 F도 아닌, 그냥 너 때문에 괴롭다... 😡</h1>', unsafe_allow_html=True)
    if st.button("분석 시작 (다음 단계로)"):
        st.session_state.step = 2
        st.rerun()

# STEP 2: 나이/성별 선택
elif st.session_state.step == 2:
    back_button(1)
    st.markdown("<h3>✅ 1단계: 당신은 누구입니까? (필수)</h3>", unsafe_allow_html=True)
    
    st.subheader("성별")
    gender_options = ["남성", "여성", "기타"]
    selected_gender = st.radio("당신의 성별은?", gender_options, index=None, horizontal=True)
    
    st.subheader("나이대")
    age_options = ["초등학생", "중학생", "고등학생", "20대 초반", "20대 중반", "20대 후반", "30대 초반", "30대 중반 이상"]
    selected_age = st.radio("당신의 나이대는?", age_options, index=None, horizontal=False)

    if st.button("다음 (기능 선택)"):
        if not selected_gender or not selected_age:
            st.warning("성별과 나이대를 모두 선택해야 다음으로 넘어갈 수 있습니다!")
        else:
            st.session_state.selected_gender = selected_gender
            st.session_state.selected_age = selected_age
            st.session_state.step = 3
            st.rerun()

# STEP 3: 기능 선택
elif st.session_state.step == 3:
    back_button(2)
    st.markdown("<h3>✅ 2단계: 어떤 기능이 필요하노?</h3>", unsafe_allow_html=True)
    modes = {"그린라이트 판독": {"icon": "🚦", "desc": "썸남/썸녀의 속마음 확률 분석"}, "사랑의 재판장": {"icon": "⚖️", "desc": "싸움의 과실 비율 판정"}, "구질구질 퇴치기": {"icon": "🌙", "desc": "전 애인에게 연락할까 말까?"}}
    cols = st.columns(3)
    for i, (name, data) in enumerate(modes.items()):
        with cols[i]:
            if st.button(f"{data['icon']} {name}", key=name):
                st.session_state.selected_mode = name
                st.session_state.step = 4
                st.rerun()

# STEP 4: 페르소나 선택
elif st.session_state.step == 4:
    back_button(3)
    st.markdown("<h3>✅ 3단계: 누구한테 상담 받을래?</h3>", unsafe_allow_html=True)
    personas = {"🤖 T발 로봇": "감정 없는 팩트 폭격", "🧚 F유리 요정": "무조건 내 편 공감", "👵 부산 욕쟁이 할매": "걸쭉한 사투리 핵직구"}
    for name, desc in personas.items():
        if st.button(f"{name} | {desc}", key=name):
            st.session_state.selected_persona = name
            st.session_state.step = 5
            st.rerun()

# STEP 5: 데이터 입력
elif st.session_state.step == 5:
    back_button(4)
    st.markdown(f"<h3>✅ 4단계: [{st.session_state.selected_mode}] 입력</h3>", unsafe_allow_html=True)
    if "그린라이트" in st.session_state.selected_mode:
        placeholder = "예: 밥 먹자고 하니 '이번 주 바빠서..' 라고 답장옴. 이거 거절임?"
        input_label = "카톡 내용 또는 행동 묘사"
    elif "재판장" in st.session_state.selected_mode:
        placeholder = "내 입장과 상대방 입장을 모두 적어주세요."
        input_label = "싸운 상황 및 대화 내용"
    else:
        placeholder = "자니..? 아니 그냥.. 잘 지내나 해서.."
        input_label = "보내고 싶은 구질구질한 카톡 내용"
    user_input = st.text_area(input_label, height=150, placeholder=placeholder)
    if st.button("분석 결과 확인 (다음 단계로)"):
        if not user_input:
            st.warning("분석할 내용을 입력해야 합니다!")
        else:
            st.session_state.input_data = user_input
            st.session_state.step = 6
            st.rerun()

# STEP 6: AI 분석 결과 페이지 (첫 번째 결과 화면)
elif st.session_state.step == 6:
    back_button(5)
    st.markdown("<h3>✅ 5단계: 분석 결과 및 판결</h3>", unsafe_allow_html=True)
    
    # AI 분석 실행
    with st.spinner("AI가 분석을 완료하고 최종 판결문을 작성 중입니다..."):
        time.sleep(1)
        mode_code = "greenlight" if "그린라이트" in st.session_state.selected_mode else "judge" if "재판장" in st.session_state.selected_mode else "ex"
        p_code = "robot" if "로봇" in st.session_state.selected_persona else "fairy" if "요정" in st.session_state.selected_persona else "granny"
                 
        score, comment, options = get_ai_response(
            mode_code, 
            st.session_state.input_data, 
            p_code, 
            st.session_state.selected_gender, 
            st.session_state.selected_age
        )
        
        st.session_state.result_score = score
        st.session_state.result_comment = comment
        st.session_state.response_options = options

    # 1. 결과 출력 디자인 (점수/과실 비율)
    if "재판장" in st.session_state.selected_mode:
        st.markdown(f"<h2>⚖️ 과실 비율 판정 결과</h2>", unsafe_allow_html=True)
        col1, col2, col3 = st.columns([1, 0.5, 1])
        col1.metric("내 과실", f"{st.session_state.result_score}%")
        col3.metric("상대방 과실", f"{100 - st.session_state.result_score}%")
    else:
        st.markdown(f"<h2>🔥 최종 확률: {st.session_state.result_score}%</h2>", unsafe_allow_html=True)
        st.progress(st.session_state.result_score)

    st.markdown("---")
    st.markdown(f'<div class="chat-box">**판결 해설:**<br>{st.session_state.result_comment}</div>', unsafe_allow_html=True)
    
    # 다음 페이지 (답장 전략)로 넘어가기
    if st.session_state.selected_mode != "사랑의 재판장" and st.session_state.response_options:
        if st.button("답장 전략 확인 (마지막 단계로)"):
            st.session_state.step = 7
            st.rerun()
    elif st.session_state.selected_mode == "사랑의 재판장":
        st.warning("재판장 모드는 판결로 끝납니다. 다른 고민을 분석하려면 처음으로 돌아가세요.")
        if st.button("👍 다른 고민 분석하기 (처음으로)"):
            st.session_state.clear()
            st.rerun()
    else:
        # 이 부분이 다시 발생하면 AI가 태그를 무시했거나 메시지가 비어있는 경우입니다.
        st.error("AI가 답장 옵션을 생성하지 못했습니다. AI 호출 오류 또는 프롬프트 준수 실패입니다.")
        if st.button("👍 다른 고민 분석하기 (처음으로)"):
            st.session_state.clear()
            st.rerun()
    
# STEP 7: 답장 전략 페이지 (마지막 화면)
elif st.session_state.step == 7:
    st.markdown("<h3>✅ 6단계: 복붙 전략 가이드</h3>", unsafe_allow_html=True)
    st.caption("AI의 전략 가이드를 확인하고 가장 효과적인 답장을 고르세요!")
    
    # 옵션 출력
    if st.session_state.response_options:
        for i, option in enumerate(st.session_state.response_options):
            st.markdown(f'<div class="option-box">', unsafe_allow_html=True)
            st.markdown(f'<p class="option-title">전략 옵션 {i+1} ({st.session_state.selected_persona})</p>', unsafe_allow_html=True)
            
            # 카톡 문구는 복사하기 쉽게 st.code를 사용
            st.markdown("**1️⃣ 카톡 문구 (복붙)**")
            st.code(option['message'].strip(), language='plaintext') 
            
            st.markdown("**2️⃣ 사용 의도 (전략)**")
            st.markdown(f"**{option['intent'].strip()}**")
            
            st.markdown("**3️⃣ 예상 반응 (후폭풍)**")
            st.markdown(f"*{option['reaction'].strip()}*")
            
            st.markdown(f'</div>', unsafe_allow_html=True)
    else:
        st.warning("죄송합니다. 답장 옵션 데이터가 유효하지 않습니다.")
    
    st.markdown("---")
    
    # 다시 시작 버튼
    if st.button("👍 다른 고민 분석하기 (처음으로)"):
        st.session_state.clear()
        st.rerun()

    # 이전 단계 돌아가기 버튼
    if st.button("⏪ 분석 결과 다시 보기"):
        st.session_state.step = 6
        st.rerun()