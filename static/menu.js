(function () {
    const items = document.querySelectorAll(".menu li");
    if (!items.length) return;
 
    // Nombre de un enlace o de la página actual, sin carpeta ni ".html"
    function nombreBase(ruta) {
        let ultimo = ruta.split("?")[0].split("#")[0].split("/").pop();
        try { ultimo = decodeURIComponent(ultimo); } catch (e) {}
        return ultimo.replace(/\.html$/i, "");
    }
 
    // Si estás en "/" o en "/inicio" (Flask), cuenta como index.html
    const equivalencias = { "": "index", "inicio": "index" };
    let actual = nombreBase(window.location.pathname);
    actual = equivalencias[actual] !== undefined ? equivalencias[actual] : actual;
 
    // Marca como "active" el renglón de la página donde estás
    let hayCoincidencia = false;
    items.forEach(item => {
        const enlace = item.querySelector("a");
        if (enlace && nombreBase(enlace.getAttribute("href")) === actual) {
            hayCoincidencia = true;
        }
    });
 
    if (hayCoincidencia) {
        items.forEach(item => {
            const enlace = item.querySelector("a");
            const esActual = enlace && nombreBase(enlace.getAttribute("href")) === actual;
            item.classList.toggle("active", Boolean(esActual));
        });
    }
 
    // Clic en cualquier parte del renglón: se selecciona y entra a la página
    items.forEach(item => {
        item.addEventListener("click", evento => {
            // Con Ctrl/Shift/Cmd se deja abrir en otra pestaña como siempre
            if (evento.ctrlKey || evento.shiftKey || evento.metaKey) return;
 
            const enlace = item.querySelector("a");
            if (!enlace) return;
 
            evento.preventDefault();
 
            // Igual que en Tareas: solo uno queda seleccionado
            items.forEach(i => i.classList.toggle("active", i === item));
 
            setTimeout(() => {
                window.location.href = enlace.getAttribute("href");
            }, 150);
        });
    });
})();