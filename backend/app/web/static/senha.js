// Olho dos campos de senha: alterna o input entre password e text, pra quem
// cadastra a senha ver o que digitou antes de salvar. Delegado no document
// porque o HTMX troca pedaços da página e o botão pode nascer depois.
document.addEventListener("click", (event) => {
  const botao = event.target.closest("[data-mostrar-senha]");
  if (!botao) return;
  const campo = botao.parentElement.querySelector("input");
  const mostrar = campo.type === "password";
  campo.type = mostrar ? "text" : "password";
  botao.setAttribute("aria-pressed", String(mostrar));
  botao.setAttribute("aria-label", mostrar ? "Esconder senha" : "Mostrar senha");
  botao.querySelector("use").setAttribute("href", `/static/icons.svg#i-${mostrar ? "olho-off" : "olho"}`);
  campo.focus();
});
