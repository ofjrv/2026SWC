import { useNavigate, Link } from "react-router-dom";
import "./login.scss";

function Login() {
  const navigate = useNavigate();

  const handleSubmit = (e) => {
    e.preventDefault(); // 폼 제출 시 페이지 리로드 방지
    // TODO: 로그인 API 호출 로직이 필요한 경우 여기에 작성
    navigate("/survey"); // 서베이 페이지로 이동
  };

  return (
    <div className="login-page">
      {/* 로고 영역 */}
      <div className="login-logo">
        {/* TODO: 로고 아이콘 이미지/svg 넣기 */}
        <span className="login-logo-icon"></span>
        {/* TODO: 서비스명 텍스트 (piuda) */}
        <span className="login-logo-text">Piuda</span>
      </div>

      {/* 인사말 영역 */}
      <div className="login-greeting">
        {/* TODO: 인사 문구 넣기 */}
        <h1>
          안녕하세요,<br />
          만나서 반가워요
        </h1>
        {/* TODO: 서브 문구 넣기 */}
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