from flask import Flask, render_template, request, session, redirect, url_for, jsonify, Response
from werkzeug.security import generate_password_hash, check_password_hash
from openpyxl import Workbook, load_workbook
from datetime import datetime
import os
import json
import uuid

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "101-779-408")
app.config["MAX_CONTENT_LENGTH"] = 8 * 1024 * 1024

CARPETA_GALERIA = os.path.join(app.root_path, "static", "galeria")
ARCHIVO_GALERIA = os.path.join(app.root_path, "galeria.json")
os.makedirs(CARPETA_GALERIA, exist_ok=True)

ARCHIVO_EXCEL = os.path.join(os.path.dirname(__file__), "alumnos.xlsx")
ARCHIVO_VISITAS = os.path.join(os.path.dirname(__file__), "visitas.xlsx")
ARCHIVO_TAREAS = os.path.join(os.path.dirname(__file__), "tareas.xlsx")

ENCABEZADOS_ALUMNOS = ["Id", "Nombre", "Edad", "Correo", "Grupo", "password"]

def tipo_imagen(datos):
    """Revisa el contenido real del archivo (no solo su nombre)."""
    if datos.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if datos.startswith(b"\xff\xd8\xff"):
        return "jpg"
    if datos[:4] == b"GIF8":
        return "gif"
    if datos[:4] == b"RIFF" and datos[8:12] == b"WEBP":
        return "webp"
    return None


def leer_galeria():
    try:
        with open(ARCHIVO_GALERIA, encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return []


def guardar_galeria(items):
    with open(ARCHIVO_GALERIA, "w", encoding="utf-8") as f:
        json.dump(items, f, ensure_ascii=False, indent=2)

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        id_alumno = request.form.get("Id", "").strip()
        password = request.form.get("password", "")

        alumno = buscar_alumno(id_alumno)
        if alumno and alumno["password"] and check_password_hash(alumno["password"], password):
            session["Id"] = alumno["id"]
            session["nombre"] = alumno["nombre"]
            return redirect(url_for("perfil"))

        return render_template("login.html", error="Número de control o contraseña incorrectos."), 401

    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


@app.errorhandler(413)
def imagen_muy_pesada(e):
    return jsonify(error="La imagen pesa demasiado (máximo 8 MB)."), 413


@app.route("/galeria.html")
def galeria():
    return render_template("galeria.html")


@app.route("/api/galeria", methods=["GET"])
def listar_galeria():
    return jsonify(leer_galeria()[::-1])


@app.route("/api/galeria", methods=["POST"])
def subir_galeria():
    archivo = request.files.get("imagen")
    if not archivo:
        return jsonify(error="No se recibió ninguna imagen."), 400

    datos = archivo.read()
    extension = tipo_imagen(datos)
    if not extension:
        return jsonify(error="El archivo no es una imagen válida (PNG, JPG, GIF o WEBP)."), 400

    nombre = uuid.uuid4().hex + "." + extension
    with open(os.path.join(CARPETA_GALERIA, nombre), "wb") as f:
        f.write(datos)

    tipo = request.form.get("tipo", "imagen")
    item = {
        "archivo": nombre,
        "autor": request.form.get("autor", "").strip()[:40] or "Anónimo",
        "titulo": request.form.get("titulo", "").strip()[:60],
        "tipo": tipo if tipo in ("dibujo", "imagen") else "imagen",
        "fecha": datetime.now().strftime("%d/%m/%Y %H:%M"),
    }

    items = leer_galeria()
    items.append(item)
    guardar_galeria(items)
    return jsonify(item), 201

def preparar_excel(archivo, hoja_nombre, encabezados):
    if not os.path.exists(archivo):
        libro = Workbook()
        hoja = libro.active
        hoja.title = hoja_nombre
        hoja.append(encabezados)
        libro.save(archivo)
        libro.close()
    else:
        libro = load_workbook(archivo)

        if hoja_nombre not in libro.sheetnames:
            hoja = libro.create_sheet(hoja_nombre)
            hoja.append(encabezados)
            libro.save(archivo)
        else:
            # Si a la hoja le falta algún encabezado (por ejemplo "password"),
            # se completa solo, sin tocar los datos que ya existen.
            hoja = libro[hoja_nombre]
            cambios = False
            for columna, titulo in enumerate(encabezados, start=1):
                if hoja.cell(row=1, column=columna).value in (None, ""):
                    hoja.cell(row=1, column=columna, value=titulo)
                    cambios = True
            if cambios:
                try:
                    libro.save(archivo)
                except PermissionError:
                    pass

        libro.close()


def buscar_alumno(id_alumno):
    preparar_excel(ARCHIVO_EXCEL, "alumnos", ENCABEZADOS_ALUMNOS)

    libro = load_workbook(ARCHIVO_EXCEL, read_only=True)
    hoja = libro["alumnos"]
    alumno = None

    for fila in hoja.iter_rows(min_row=2, values_only=True):
        fila = list(fila) + [None] * 6
        if fila[0] is not None and str(fila[0]).strip() == str(id_alumno).strip():
            alumno = {
                "id": str(fila[0]).strip(),
                "nombre": str(fila[1] or ""),
                "edad": str(fila[2] or ""),
                "correo": str(fila[3] or ""),
                "grupo": str(fila[4] or ""),
                "password": str(fila[5] or ""),
            }
            break

    libro.close()
    return alumno


@app.route("/")
def formulario():
    return render_template("formulario.html")


@app.route("/registro")
def mostrar_registro():
    return render_template("formulario.html")


@app.route("/index.html")
@app.route("/inicio")
def inicio():
    total_visitas = registrar_visita()
    return render_template("index.html", total_visitas=total_visitas)


@app.route("/registrar", methods=["POST"])
def registrar():
    campos = ["Id", "nombre", "edad", "correo", "grupo"]

    if not all(request.form.get(campo, "").strip() for campo in campos):
        return "Completa todos los campos del formulario.", 400

    ncontrol = request.form["Id"].strip()
    nombre = request.form["nombre"].strip()
    edad_texto = request.form["edad"].strip()
    correo = request.form["correo"].strip().lower()
    grupo = request.form["grupo"].strip()
    password = request.form.get("password", "")

    if len(password) < 6:
        return "La contraseña debe tener al menos 6 caracteres.", 400

    try:
        edad = int(edad_texto)
        if edad < 1:
            return "La edad debe ser mayor que cero.", 400
    except ValueError:
        return "La edad debe ser un número válido.", 400

    preparar_excel(ARCHIVO_EXCEL, "alumnos", ENCABEZADOS_ALUMNOS)

    libro = load_workbook(ARCHIVO_EXCEL)
    hoja = libro["alumnos"]

    for fila in hoja.iter_rows(min_row=2, values_only=True):
        fila = list(fila) + [None] * 5
        id_existente = str(fila[0] or "").strip()
        correo_existente = str(fila[3] or "").strip().lower()

        if id_existente == ncontrol:
            libro.close()
            return (
                "Ese número de control ya está registrado. "
                "Utiliza el formulario de acceso si ya tienes una cuenta."
            ), 409

        if correo_existente == correo:
            libro.close()
            return "Ese correo ya está registrado con otro alumno.", 409

    hoja.append([ncontrol, nombre, edad, correo, grupo, generate_password_hash(password)])

    try:
        libro.save(ARCHIVO_EXCEL)
    except PermissionError:
        libro.close()
        return (
            "No se pudo guardar el registro. "
            "Cierra el archivo alumnos.xlsx si lo tienes abierto en Excel."
        ), 500

    libro.close()

    session["Id"] = ncontrol
    session["nombre"] = nombre
    session["edad"] = edad
    session["correo"] = correo
    session["grupo"] = grupo

    return redirect(url_for("perfil"))

def registrar_visita():
    preparar_excel(
        ARCHIVO_VISITAS,
        "Visitas",
        ["Numero de visita", "Fecha", "Hora"]
    )

    libro = load_workbook(ARCHIVO_VISITAS)
    hoja = libro["Visitas"]

    numero_visita = hoja.max_row
    ahora = datetime.now()

    hoja.append([
        numero_visita,
        ahora.strftime("%d/%m/%Y"),
        ahora.strftime("%H:%M:%S")
    ])

    libro.save(ARCHIVO_VISITAS)
    libro.close()

    return numero_visita

@app.route("/contador")
def contador():
    preparar_excel(
        ARCHIVO_VISITAS,
        "Visitas",
        ["Numero de visita", "Fecha", "Hora"]
    )

    libro = load_workbook(ARCHIVO_VISITAS, read_only=True)
    total = max(0, libro["Visitas"].max_row - 1)
    libro.close()

    return jsonify({"visitas": total})

@app.route("/materias.html")
@app.route("/materias")
@app.route("/Materias a cursar")
def pagina_materias():
    return render_template("materias.html")


@app.route("/tareas.html")
@app.route("/tareas")
def pagina_tareas():
    return render_template("tareas.html")


@app.route("/calificaciones.html")
@app.route("/calificaciones")
def pagina_calificaciones():
    return render_template("calificaciones.html")


@app.route("/dibujo.html")
def dibujo():
    return render_template("dibujo.html")

def preparar_excel_tareas():
    preparar_excel(
        ARCHIVO_TAREAS,
        "Tareas",
        [
            "ID_Tarea",
            "IdAlumno",
            "Materia",
            "Titulo",
            "Descripcion",
            "Completada"
        ]
    )


def leer_tareas_alumno(id_alumno):
    preparar_excel_tareas()

    libro = load_workbook(ARCHIVO_TAREAS, read_only=True)
    hoja = libro["Tareas"]
    tareas_alumno = []

    for fila in hoja.iter_rows(min_row=2, values_only=True):
        if len(fila) < 6 or fila[1] is None:
            continue

        if str(fila[1]).strip() == str(id_alumno).strip():
            tareas_alumno.append({
                "id": str(fila[0] or ""),
                "materia": str(fila[2] or "").strip(),
                "titulo": str(fila[3] or ""),
                "descripcion": str(fila[4] or ""),
                "completada": str(fila[5] or "").strip().lower()
                in ("true", "1", "si", "sí", "completada")
            })

    libro.close()
    return tareas_alumno


@app.route("/perfil.html")
@app.route("/perfil")
def perfil():
    if "Id" not in session:
        return redirect(url_for("mostrar_registro"))

    # Los datos se leen del Excel, no de la sesión
    alumno = buscar_alumno(session["Id"])
    if alumno is None:
        session.clear()
        return redirect(url_for("mostrar_registro"))

    id_alumno = alumno["id"]
    tareas_alumno = leer_tareas_alumno(id_alumno)

    materias = [
        "Matemáticas",
        "Lengua y Comunicación",
        "Humanidades",
        "Química"
    ]

    progreso_materias = {}

    for materia in materias:
        tareas_materia = [
            tarea for tarea in tareas_alumno
            if tarea["materia"].casefold() == materia.casefold()
        ]

        total = len(tareas_materia)
        completadas = sum(
            1 for tarea in tareas_materia if tarea["completada"]
        )

        porcentaje = round(completadas / total * 100) if total else 0

        progreso_materias[materia] = {
            "total": total,
            "completadas": completadas,
            "porcentaje": porcentaje
        }

    total_tareas = len(tareas_alumno)
    tareas_completadas = sum(
        1 for tarea in tareas_alumno if tarea["completada"]
    )

    progreso_general = (
        round(tareas_completadas / total_tareas * 100)
        if total_tareas else 0
    )

    return render_template(
        "perfil.html",
        nombre=alumno["nombre"],
        edad=alumno["edad"],
        id_alumno=id_alumno,
        correo=alumno["correo"],
        grupo=alumno["grupo"],
        progreso_materias=progreso_materias,
        total_tareas=total_tareas,
        tareas_completadas=tareas_completadas,
        progreso_general=progreso_general
    )

@app.route("/sitemap.xml")
def sitemap():
    base_url = "https://creceydomina.pythonanywhere.com"

    paginas = [
        f"{base_url}/",
        f"{base_url}/inicio",
        f"{base_url}/galeria.html",
        f"{base_url}/materias",
        f"{base_url}/tareas",
        f"{base_url}/calificaciones",
        f"{base_url}/dibujo.html",
]

    contenido = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
    ]

    for pagina in paginas:
        contenido.append(f"<url><loc>{pagina}</loc></url>")

    contenido.append("</urlset>")

    return Response(
        "\n".join(contenido),
        mimetype="application/xml"
    )

@app.route("/robots.txt")
def robots():
    texto = (
        "User-agent: *\n"
        "Allow: /\n"
        "Disallow: /perfil\n"
        "Disallow: /login\n"
        "Disallow: /logout\n"
        "Disallow: /registrar\n"
        "Disallow: /api/\n"
        "\n"
        "Sitemap: https://creceydomina.pythonanywhere.com/sitemap.xml\n"
    )
    return Response(texto, mimetype="text/plain")

if __name__ == "__main__":
    app.run(debug=True)
