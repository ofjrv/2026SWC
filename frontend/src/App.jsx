import { BrowserRouter, Routes, Route, useLocation } from "react-router-dom";
import Navbar from "./components/common/navbar";
import Calendar from "./pages/calendar/calendar";
import DayDetail from "./pages/dayDetail/dayDetail"; // 추가된 부분
import Prediction from "./pages/prediction/prediction";
import Profile from "./pages/profile/profile";
import Login from "./pages/onboarding/login";
import Survey from "./pages/onboarding/survey";
import Signup from "./pages/onboarding/signup"; // 추가된 부분
import "./App.scss";

function Layout() {
  const location = useLocation();
  const noNavbarPaths = ["/","/login", "/survey", "/signup"]; // "/signup" 추가
  const currentPath = location.pathname.replace(/\/$/, "") || "/";
  const showNavbar = !noNavbarPaths.includes(location.pathname);

  return (
    <>
      {showNavbar && <Navbar />}
      <Routes>
        <Route path="/" element={<Login />} />
        <Route path="/login" element={<Login />} />
        <Route path="/signup" element={<Signup />} /> {/* 추가된 부분 */}
        <Route path="/survey" element={<Survey />} />
        <Route path="/calendar" element={<Calendar />} />
        <Route path="/day/:date" element={<DayDetail />} /> {/* 추가된 부분 */}
        <Route path="/prediction" element={<Prediction />} />
        <Route path="/profile" element={<Profile />} />
      </Routes>
    </>
  );
}

function App() {
  return (
    // 바깥 배경 영역
    <div className="app-background">
      {/* 393x852 고정 프레임 */}
      <div className="app-frame">
        <BrowserRouter>
          <Layout />
        </BrowserRouter>
      </div>
    </div>
  );
}

export default App;
