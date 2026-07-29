import { NavLink } from "react-router-dom";
import "./navbar.scss";

function Navbar() {
  const navItems = [
    { path: "/calendar", label: "캘린더", icon: "📅" },
    { path: "/prediction", label: "예측", icon: "📈" },
    { path: "/profile", label: "프로필", icon: "👤" },
  ];

  return (
    <nav className="navbar">
      <ul className="navbar-list">
        {navItems.map((item) => (
          <li key={item.path}>
            <NavLink
              to={item.path}
              className={({ isActive }) =>
                isActive ? "nav-link active" : "nav-link"
              }
            >
              <span className="nav-icon">{item.icon}</span>
              <span className="nav-label">{item.label}</span>
            </NavLink>
          </li>
        ))}
      </ul>
    </nav>
  );
}

export default Navbar;