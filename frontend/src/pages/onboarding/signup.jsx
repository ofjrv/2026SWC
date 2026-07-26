import "./signup.scss";
import React, { useState } from "react";
import { useNavigate } from "react-router-dom";

function Signup() {
  const navigate = useNavigate();

  // 입력값 상태 관리
  const [formData, setFormData] = useState({
    name: "",
    email: "",
    password: "",
    passwordConfirm: "",
    birthdate: "",
  });

  // 약관 동의 상태 관리
  const [agreements, setAgreements] = useState({
    terms: false, // 필수
    privacy: false, // 선택
    dataUsage: false, // 선택
  });

  // 입력 변경 핸들러
  const handleChange = (e) => {
    const { id, value } = e.target;
    setFormData((prev) => ({ ...prev, [id]: value }));
  };

  // 체크박스 변경 핸들러
  const handleCheckboxChange = (e) => {
    const { name, checked } = e.target;
    setAgreements((prev) => ({ ...prev, [name]: checked }));
  };

  // 폼 제출 핸들러
  const handleSubmit = (e) => {
    e.preventDefault();
    // TODO: 가입하기 완료 시 동작 (예: 설문 페이지 이동)
    navigate("/survey");
  };

  return (
    <div className="signup-page">
      {/* 헤더 (뒤로가기 + 타이틀) */}
      <header className="signup-header">
        <button 
          type="button" 
          className="back-button" 
          onClick={() => navigate(-1)}
        >
          {/* TODO: 뒤로가기 아이콘 (SVG 또는 문자) */}
          &lt;
        </button>
        <h1 className="header-title">가입하기</h1>
      </header>

      {/* 회원가입 폼 */}
      <form className="signup-form" onSubmit={handleSubmit}>
        {/* 이름 */}
        <div className="signup-field">
          <label htmlFor="name">이름</label>
          <input
            id="name"
            type="text"
            placeholder="이름을 입력하세요"
            value={formData.name}
            onChange={handleChange}
          />
        </div>

        {/* 이메일 */}
        <div className="signup-field">
          <label htmlFor="email">이메일</label>
          <input
            id="email"
            type="email"
            placeholder="이메일을 입력하세요"
            value={formData.email}
            onChange={handleChange}
          />
        </div>

        {/* 비밀번호 */}
        <div className="signup-field">
          <label htmlFor="password">비밀번호</label>
          <input
            id="password"
            type="password"
            placeholder="8자 이상 입력하세요"
            value={formData.password}
            onChange={handleChange}
          />
        </div>

        {/* 비밀번호 확인 */}
        <div className="signup-field">
          <label htmlFor="passwordConfirm">비밀번호 확인</label>
          <input
            id="passwordConfirm"
            type="password"
            placeholder="비밀번호를 다시 입력하세요"
            value={formData.passwordConfirm}
            onChange={handleChange}
          />
        </div>

        {/* 생년월일 (선택) */}
        <div className="signup-field">
          <label htmlFor="birthdate">생년월일 (선택)</label>
          <input
            id="birthdate"
            type="text"
            placeholder="YYYY.MM.DD"
            value={formData.birthdate}
            onChange={handleChange}
          />
        </div>

        {/* 약관 동의 박스 */}
        <div className="signup-agreement-box">
          <label className="checkbox-label">
            <input
              type="checkbox"
              name="terms"
              checked={agreements.terms}
              onChange={handleCheckboxChange}
            />
            <span>서비스 이용약관 동의 (필수)</span>
          </label>

          <label className="checkbox-label">
            <input
              type="checkbox"
              name="privacy"
              checked={agreements.privacy}
              onChange={handleCheckboxChange}
            />
            <span>개인정보 수집 및 이용 동의 (선택)</span>
          </label>

          <label className="checkbox-label">
            <input
              type="checkbox"
              name="dataUsage"
              checked={agreements.dataUsage}
              onChange={handleCheckboxChange}
            />
            <span>비식별 데이터 활용 동의 (선택)</span>
          </label>
        </div>

        {/* 가입하기 버튼 */}
        <button type="submit" className="signup-button">
          가입하기
        </button>
      </form>
    </div>
  );
}

export default Signup;