import { NavLink } from "react-router-dom";
import "./navbar.scss";

function Navbar() {
  const navItems = [
    { path: "/calendar", label: "캘린더" },
    { path: "/prediction", label: "예측" },
    { path: "/profile", label: "프로필" },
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
              {item.label}
            </NavLink>
          </li>
        ))}
      </ul>
    </nav>
  );
}

export default Navbar;
