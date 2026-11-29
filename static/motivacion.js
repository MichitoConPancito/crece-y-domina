const frases = [
  "¡Cada tarea terminada te acerca a dominar la materia!",
  "Un pequeño avance hoy es un gran logro mañana.",
  "Equivocarte es parte de aprender. ¡Sigue intentando!",
  "Tú puedes con esto, un paso a la vez.",
  "Crece cada día, domina cada reto.",
  "Gohan cuida a las criaturas y a los animales que tanto ame, te lo encargo.",
  "¿Como llegamos hasta aquí?."
];

function mostrarMotivacion() {
  const aviso = document.createElement("div");
  aviso.className = "motivacion";
  aviso.textContent = frases[Math.floor(Math.random() * frases.length)];
  document.body.appendChild(aviso);
  setTimeout(() => aviso.remove(), 9000); // 9 segundos
}

window.addEventListener("load", mostrarMotivacion);