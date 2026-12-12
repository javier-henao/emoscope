// Radar de Relación: mejora progresiva. Sin este script la página funciona igual.
document.querySelectorAll("[data-rr-print]").forEach((button) => {
  button.hidden = false;
  button.addEventListener("click", () => {
    document.querySelectorAll(".rr-method").forEach((details) => {
      details.open = true;
    });
    window.print();
  });
});
