// Footer.jsx
import "./footer.scss";

function Footer({ prevLabel = "이전", nextLabel = "다음", onPrev, onNext }) {
  return (
    <div className="app-footer">
      <button type="button" className="footer-prev" onClick={onPrev}>
        {prevLabel}
      </button>
      <button type="button" className="footer-next" onClick={onNext}>
        {nextLabel}
      </button>
    </div>
  );
}

export default Footer;