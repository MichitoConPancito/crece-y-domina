function guardardato(clave,valor) {
    localStorage.setItem(clave,valor);
}

function obtenerDato(clave) {
    return localStorage.getItem(clave) ||"";
}