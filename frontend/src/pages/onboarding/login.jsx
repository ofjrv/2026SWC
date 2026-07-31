import { useState } from "react";
import { useNavigate, Link } from "react-router-dom";
import "./login.scss";
import logo from "../../assets/img/mainIcon.png";

function Login() {
  const navigate = useNavigate();

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");

  const handleSubmit = async (e) => {
    e.preventDefault();

    try {
      const response = await fetch("http://localhost:8000/api/accounts/login/", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email, password }),
      });

      if (!response.ok) {
        alert("이메일 또는 비밀번호가 올바르지 않아요.");
        return;
      }

      const data = await response.json();

      localStorage.setItem("accessToken", data.access);
      localStorage.setItem("refreshToken", data.refresh);

      const profileRes = await fetch("http://localhost:8000/api/accounts/profile/", {
        headers: { Authorization: `Bearer ${data.access}` },
      });
      const profile = await profileRes.json();

      if (profile.self_diagnosis_completed) {
        navigate("/calendar");
      } else {
        navigate("/survey");
      }
    } catch (error) {
      console.error("로그인 실패:", error);
      alert("서버에 연결할 수 없어요. 백엔드 서버가 켜져 있는지 확인해주세요.");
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
            value={email}
            onChange={(e) => setEmail(e.target.value)}
          />
        </div>

        {/* 비밀번호 입력 */}
        <div className="login-field">
          <label htmlFor="password">비밀번호</label>
          <input
            id="password"
            type="password"
            placeholder="8자 이상 입력하세요"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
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