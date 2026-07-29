import "./signup.scss";
import React, { useState } from "react";
import { useNavigate } from "react-router-dom";

// 생년월일 관련 데이터
const currentYear = new Date().getFullYear();
const yearOptions = Array.from({ length: 100 }, (_, i) => currentYear - i);
const monthOptions = Array.from({ length: 12 }, (_, i) => i + 1);
const getDayOptions = (year, month) => {
  const daysInMonth = new Date(year, month, 0).getDate();
  return Array.from({ length: daysInMonth }, (_, i) => i + 1);
};
const pad2 = (n) => String(n).padStart(2, "0");

function Signup() {
  const navigate = useNavigate();

  const [formData, setFormData] = useState({
    name: "",
    email: "",
    password: "",
    passwordConfirm: "",
  });

  const [agreements, setAgreements] = useState({
    terms: false, // 필수
    privacy: false, // 선택
    dataUsage: false, // 선택
  });

  const [touched, setTouched] = useState({
    name: false,
    email: false,
    password: false,
    passwordConfirm: false,
    birthdate: false,
  });

  // 생년월일: 선택 전엔 null
  const [birthYear, setBirthYear] = useState(null);
  const [birthMonth, setBirthMonth] = useState(null);
  const [birthDay, setBirthDay] = useState(null);

  // 어떤 드롭다운이 열려있는지 ("year" | "month" | "day" | null)
  const [openDropdown, setOpenDropdown] = useState(null);

  const dayOptions = birthYear && birthMonth ? getDayOptions(birthYear, birthMonth) : [];

  const handleChange = (e) => {
    const { id, value } = e.target;
    setFormData((prev) => ({ ...prev, [id]: value }));
  };

  const handleBlur = (e) => {
    const { id } = e.target;
    setTouched((prev) => ({ ...prev, [id]: true }));
  };

  const handleCheckboxChange = (e) => {
    const { name, checked } = e.target;
    setAgreements((prev) => ({ ...prev, [name]: checked }));
  };

  const handleYearSelect = (y) => {
    setBirthYear(y);
    setOpenDropdown(null);
    setTouched((prev) => ({ ...prev, birthdate: true }));
  };

  const handleMonthSelect = (m) => {
    setBirthMonth(m);
    setOpenDropdown(null);
    setTouched((prev) => ({ ...prev, birthdate: true }));
  };

  const handleDaySelect = (d) => {
    setBirthDay(d);
    setOpenDropdown(null);
    setTouched((prev) => ({ ...prev, birthdate: true }));
  };

  // ---------- 유효성 검사 ----------
  const errors = {
    name: formData.name.trim() === "" ? "이름을 입력해주세요" : "",
    email:
      formData.email.trim() === ""
        ? "이메일을 입력해주세요"
        : !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(formData.email)
        ? "올바른 이메일 형식이 아니에요"
        : "",
    password:
      formData.password === ""
        ? "비밀번호를 입력해주세요"
        : formData.password.length < 8
        ? "비밀번호는 8자 이상이어야 해요"
        : "",
    passwordConfirm:
      formData.passwordConfirm === ""
        ? "비밀번호를 다시 입력해주세요"
        : formData.passwordConfirm !== formData.password
        ? "비밀번호가 일치하지 않아요"
        : "",
    birthdate:
      !birthYear || !birthMonth || !birthDay ? "생년월일을 모두 선택해주세요" : "",
  };

  const isFormValid =
    errors.name === "" &&
    errors.email === "" &&
    errors.password === "" &&
    errors.passwordConfirm === "" &&
    errors.birthdate === "" &&
    agreements.terms; // 필수 약관 동의까지 체크되어야 함
  // ---------------------------------

  const handleSubmit = (e) => {
    e.preventDefault();

    if (!isFormValid) {
      // 제출 시도하면 모든 필드를 touched 처리해서 에러 메시지 다 보이게 함
      setTouched({
        name: true,
        email: true,
        password: true,
        passwordConfirm: true,
        birthdate: true,
      });
      return;
    }

    const birthdate = `${birthYear}.${pad2(birthMonth)}.${pad2(birthDay)}`;
    console.log({ ...formData, birthdate, ...agreements });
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
          &lt;
        </button>
        <h1 className="header-title">가입하기</h1>
      </header>

      {/* 회원가입 폼 */}
      <form className="signup-form" onSubmit={handleSubmit} noValidate>
        {/* 이름 */}
        <div className="signup-field">
          <label htmlFor="name">이름</label>
          <input
            id="name"
            type="text"
            placeholder="이름을 입력하세요"
            value={formData.name}
            onChange={handleChange}
            onBlur={handleBlur}
            className={touched.name && errors.name ? "input-error" : ""}
          />
          {touched.name && errors.name && (
            <p className="field-error-message">{errors.name}</p>
          )}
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
            onBlur={handleBlur}
            className={touched.email && errors.email ? "input-error" : ""}
          />
          {touched.email && errors.email && (
            <p className="field-error-message">{errors.email}</p>
          )}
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
            onBlur={handleBlur}
            className={touched.password && errors.password ? "input-error" : ""}
          />
          {touched.password && errors.password && (
            <p className="field-error-message">{errors.password}</p>
          )}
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
            onBlur={handleBlur}
            className={
              touched.passwordConfirm && errors.passwordConfirm ? "input-error" : ""
            }
          />
          {touched.passwordConfirm && errors.passwordConfirm && (
            <p className="field-error-message">{errors.passwordConfirm}</p>
          )}
        </div>

        {/* 생년월일 - 드롭다운 3개 (년/월/일) */}
        <div className="signup-field">
          <label>생년월일</label>

          <div className="birth-select-row">
            {/* 연도 */}
            <div className="birth-select-wrapper">
              <button
                type="button"
                className={
                  "birth-value-box" + (touched.birthdate && !birthYear ? " input-error" : "")
                }
                onClick={() => setOpenDropdown(openDropdown === "year" ? null : "year")}
              >
                {birthYear ?? "년도"}
              </button>

              {openDropdown === "year" && (
                <ul className="birth-options-list">
                  {yearOptions.map((y) => (
                    <li
                      key={y}
                      className={y === birthYear ? "selected" : ""}
                      onClick={() => handleYearSelect(y)}
                    >
                      {y}
                    </li>
                  ))}
                </ul>
              )}
            </div>

            {/* 월 */}
            <div className="birth-select-wrapper">
              <button
                type="button"
                className={
                  "birth-value-box" + (touched.birthdate && !birthMonth ? " input-error" : "")
                }
                onClick={() => setOpenDropdown(openDropdown === "month" ? null : "month")}
              >
                {birthMonth ? pad2(birthMonth) : "월"}
              </button>

              {openDropdown === "month" && (
                <ul className="birth-options-list">
                  {monthOptions.map((m) => (
                    <li
                      key={m}
                      className={m === birthMonth ? "selected" : ""}
                      onClick={() => handleMonthSelect(m)}
                    >
                      {pad2(m)}
                    </li>
                  ))}
                </ul>
              )}
            </div>

            {/* 일 */}
            <div className="birth-select-wrapper">
              <button
                type="button"
                className={
                  "birth-value-box" + (touched.birthdate && !birthDay ? " input-error" : "")
                }
                onClick={() =>
                  birthYear && birthMonth && setOpenDropdown(openDropdown === "day" ? null : "day")
                }
                disabled={!birthYear || !birthMonth}
              >
                {birthDay ? pad2(birthDay) : "일"}
              </button>

              {openDropdown === "day" && (
                <ul className="birth-options-list">
                  {dayOptions.map((d) => (
                    <li
                      key={d}
                      className={d === birthDay ? "selected" : ""}
                      onClick={() => handleDaySelect(d)}
                    >
                      {pad2(d)}
                    </li>
                  ))}
                </ul>
              )}
            </div>
          </div>

          {touched.birthdate && errors.birthdate && (
            <p className="field-error-message">{errors.birthdate}</p>
          )}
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
        <button type="submit" className="signup-button" disabled={!isFormValid}>
          가입하기
        </button>
      </form>
    </div>
  );
}

export default Signup;