import { useNavigate, Link } from "react-router-dom";
import "./login.scss";
import logo from "../../assets/img/mainIcon.png";

function Login() {
  const navigate = useNavigate();

  const handleSubmit = (e) => {
    e.preventDefault(); // 폼 제출 시 페이지 리로드 방지
    // TODO: 로그인 API 호출 로직이 필요한 경우 여기에 작성

    // TODO(백엔드 연결 시): localStorage 대신 로그인 응답값(예: res.data.surveyCompleted)으로 판단
    const surveyCompleted = localStorage.getItem("surveyCompleted") === "true";

    if (surveyCompleted) {
      navigate("/calendar");
    } else {
      navigate("/survey");
    }
  };

  return (
    <div className="login-page">
      {/* 로고 영역 */}
      <div className="login-logo">
        <img src={logo} alt="피우다 로고" className="login-logo-icon" />
        <span className="login-logo-text">Piuda</span>
      </div>

      {/* 인사말 영역 */}
      <div className="login-greeting">
        <h1>
          안녕하세요,<br />
          만나서 반가워요
        </h1>
        <p className="login-subtext">로그인하여 나의 감정을 예측해보세요.</p>
      </div>

      {/* 로그인 폼 */}
      <form className="login-form" onSubmit={handleSubmit}>
        {/* 이메일 입력 */}
        <div className="login-field">
          <label htmlFor="email">이메일</label>
          <input
            id="email"
            type="email"
            placeholder="이메일을 입력하세요"
            // TODO: value, onChange 연결
          />
        </div>

        {/* 비밀번호 입력 */}
        <div className="login-field">
          <label htmlFor="password">비밀번호</label>
          <input
            id="password"
            type="password"
            placeholder="8자 이상 입력하세요"
            // TODO: value, onChange 연결
          />
        </div>

        {/* 로그인 버튼 */}
        <button type="submit" className="login-button">
          로그인
        </button>
      </form>

      {/* 회원가입 링크 */}
      <div className="login-signup-link">
        <span>계정이 없으신가요? </span>
        <Link to="/signup">
          <strong>회원가입</strong>
        </Link>
      </div>
    </div>
  );
}

export default Login;