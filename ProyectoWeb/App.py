import datetime
import decimal
import json
import os
from functools import wraps

import mysql.connector
from flask import Flask, flash, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

app = Flask(__name__, template_folder="templates", static_folder="static")
app.secret_key = os.environ.get("FLASK_SECRET_KEY") or os.urandom(32)

DB_CONFIG = {
    "host": os.environ.get("MYSQL_HOST", "127.0.0.1"),
    "port": int(os.environ.get("MYSQL_PORT", "3306")),
    "user": os.environ.get("MYSQL_USER", "root"),
    "password": os.environ.get("MYSQL_PASSWORD", ""),
    "database": os.environ.get("MYSQL_DATABASE", "dentalclinic_db"),
    "charset": "utf8mb4",
}

VALID_APPT_STATES = {"Confirmada", "En Espera", "En Sillón", "Finalizada", "Cancelada"}
VALID_CHAIR_STATES = {"Disponible", "Ocupado", "Esterilización", "Mantenimiento"}
VALID_PLAN_STATES = {"Pendiente", "En Curso", "Completado"}
VALID_ODONTO_STATES = {"sano", "caries", "resina", "corona", "endodoncia", "ausente"}


def get_db():
    return mysql.connector.connect(**DB_CONFIG)


def to_json_safe(value):
    if isinstance(value, decimal.Decimal):
        return float(value)
    if isinstance(value, (datetime.date, datetime.datetime)):
        return value.isoformat()
    if isinstance(value, datetime.timedelta):
        return str(value)
    return value


def serialize_row(row):
    if row is None:
        return None
    return {k: to_json_safe(v) for k, v in row.items()}


def serialize_rows(rows):
    return [serialize_row(r) for r in rows]


def query_all(sql, params=()):
    conn = get_db()
    try:
        cur = conn.cursor(dictionary=True)
        cur.execute(sql, params)
        return serialize_rows(cur.fetchall())
    finally:
        conn.close()


def query_one(sql, params=()):
    conn = get_db()
    try:
        cur = conn.cursor(dictionary=True)
        cur.execute(sql, params)
        return serialize_row(cur.fetchone())
    finally:
        conn.close()


def execute_sql(sql, params=()):
    conn = get_db()
    try:
        cur = conn.cursor()
        cur.execute(sql, params)
        conn.commit()
        return cur.lastrowid
    finally:
        conn.close()


def add_minutes_hhmm(hora_str, minutes=45):
    try:
        parts = [int(x) for x in hora_str.split(":")[:2]]
        total = parts[0] * 60 + parts[1] + minutes
        return f"{(total // 60) % 24:02d}:{total % 60:02d}"
    except Exception:
        return "10:00"


def ensure_seed_data():
    """Inicializa datos de demostración si la tabla usuarios está vacía."""
    try:
        row = query_one("SELECT COUNT(*) AS total FROM usuarios")
    except Exception:
        return

    if row and row["total"] > 0:
        return

    today_str = datetime.date.today().isoformat()
    tomorrow_str = (datetime.date.today() + datetime.timedelta(days=1)).isoformat()

    admin_id = execute_sql(
        "INSERT INTO usuarios (rol, nombre, apellidos, email, cedula_profesional, telefono, password_hash, estado) "
        "VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
        ("admin", "Carlos", "Mendoza", "admin@odontoclinic.com", "ADM-001", "55-1000-2000", generate_password_hash("Admin2026!"), "Activo"),
    )
    _ = admin_id

    doc1_u = execute_sql(
        "INSERT INTO usuarios (rol, nombre, apellidos, email, cedula_profesional, telefono, password_hash, estado) "
        "VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
        ("doctor", "Dr. Alejandro", "Morales", "dr.morales@odontoclinic.com", "849201-MEX", "55-3341-9088", generate_password_hash("Doctor2026!"), "Activo"),
    )
    doc2_u = execute_sql(
        "INSERT INTO usuarios (rol, nombre, apellidos, email, cedula_profesional, telefono, password_hash, estado) "
        "VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
        ("doctor", "Dra. Elena", "Ríos", "dra.rios@odontoclinic.com", "910244-MEX", "55-4411-2200", generate_password_hash("Doctor2026!"), "Activo"),
    )
    doc3_u = execute_sql(
        "INSERT INTO usuarios (rol, nombre, apellidos, email, cedula_profesional, telefono, password_hash, estado) "
        "VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
        ("doctor", "Dr. Ricardo", "Salinas", "dr.salinas@odontoclinic.com", "783109-MEX", "55-7722-3311", generate_password_hash("Doctor2026!"), "Activo"),
    )

    m1 = execute_sql(
        "INSERT INTO medicos (usuario_id, nombre, apellidos, cedula, especialidad, email, telefono, sillon_id, turno, dias_atencion, experiencia_anos, estado, observaciones) "
        "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
        (doc1_u, "Dr. Alejandro", "Morales", "849201-MEX", "Ortodoncia", "dr.morales@odontoclinic.com", "55-3341-9088", 2, "Matutino (08:00-14:00)", "Lunes a Viernes", 11, "En Consulta", "Certificación Invisalign Provider"),
    )
    m2 = execute_sql(
        "INSERT INTO medicos (usuario_id, nombre, apellidos, cedula, especialidad, email, telefono, sillon_id, turno, dias_atencion, experiencia_anos, estado, observaciones) "
        "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
        (doc2_u, "Dra. Elena", "Ríos", "910244-MEX", "Odontología General", "dra.rios@odontoclinic.com", "55-4411-2200", 1, "Completo (08:00-17:00)", "Lunes a Sábado", 8, "En Consulta", "Estética dental y odontopediatría"),
    )
    m3 = execute_sql(
        "INSERT INTO medicos (usuario_id, nombre, apellidos, cedula, especialidad, email, telefono, sillon_id, turno, dias_atencion, experiencia_anos, estado, observaciones) "
        "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
        (doc3_u, "Dr. Ricardo", "Salinas", "783109-MEX", "Endodoncia & Cirugía", "dr.salinas@odontoclinic.com", "55-7722-3311", 3, "Vespertino (14:00-20:00)", "Martes a Sábado", 14, "Disponible", "Microcirugía apical y exodoncia"),
    )

    execute_sql("UPDATE sillones SET medico_actual_id = %s WHERE id = 1", (m2,))
    execute_sql("UPDATE sillones SET medico_actual_id = %s WHERE id = 2", (m1,))
    execute_sql("UPDATE sillones SET medico_actual_id = %s WHERE id = 3", (m3,))

    pac1_u = execute_sql(
        "INSERT INTO usuarios (rol, nombre, apellidos, email, telefono, password_hash, estado) "
        "VALUES (%s, %s, %s, %s, %s, %s, %s)",
        ("paciente", "Uriel", "Manzano", "uriel.manzano@correo.com", "55-4123-8890", generate_password_hash("Paciente2026!"), "Activo"),
    )

    p1 = execute_sql(
        "INSERT INTO pacientes (usuario_id, expediente, nombre, apellidos, email, telefono, edad, sexo, alergias, tratamiento_principal, fase_tratamiento, progreso_tratamiento, medico_id, estado, proxima_limpieza) "
        "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
        (pac1_u, "#OD-4092", "Uriel", "Manzano", "uriel.manzano@correo.com", "55-4123-8890", 24, "Masculino", "Ninguna conocida", "Ortodoncia Vestibular", "Fase 4 de 8 (Alineación)", 55, m1, "En Tratamiento", "Feb 2027"),
    )
    p2 = execute_sql(
        "INSERT INTO pacientes (expediente, nombre, apellidos, email, telefono, edad, sexo, alergias, tratamiento_principal, fase_tratamiento, progreso_tratamiento, medico_id, estado, proxima_limpieza) "
        "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
        ("#OD-3811", "Sofía", "Valencia Mendoza", "sofia.valencia@correo.com", "55-9872-3341", 26, "Femenino", "Penicilina", "Ortodoncia Metálica", "Fase 2 · Ajuste de Arcos", 40, m1, "En Tratamiento", "Mar 2027"),
    )
    p3 = execute_sql(
        "INSERT INTO pacientes (expediente, nombre, apellidos, email, telefono, edad, sexo, alergias, tratamiento_principal, fase_tratamiento, progreso_tratamiento, medico_id, estado, proxima_limpieza) "
        "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
        ("#OD-4209", "Camila", "Navarro", "camila.navarro@correo.com", "55-6671-9022", 28, "Femenino", "Ninguna conocida", "Endodoncia Molar #46", "Sesión 2 de 2", 80, m3, "En Control", "Ene 2027"),
    )
    p4 = execute_sql(
        "INSERT INTO pacientes (expediente, nombre, apellidos, email, telefono, edad, sexo, alergias, tratamiento_principal, fase_tratamiento, progreso_tratamiento, medico_id, estado, proxima_limpieza) "
        "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
        ("#OD-4415", "Lucía", "Paredes Vargas", "lucia.paredes@correo.com", "55-8821-4402", 8, "Femenino", "Ninguna conocida", "Odontopediatría & Sellantes", "Control Semestral", 100, m2, "Alta Médica", "May 2027"),
    )

    execute_sql(
        "INSERT INTO citas (paciente_id, medico_id, sillon_id, servicio_id, fecha, hora_inicio, hora_fin, motivo, estado) VALUES "
        "(%s, %s, %s, %s, %s, %s, %s, %s, %s),"
        "(%s, %s, %s, %s, %s, %s, %s, %s, %s),"
        "(%s, %s, %s, %s, %s, %s, %s, %s, %s),"
        "(%s, %s, %s, %s, %s, %s, %s, %s, %s),"
        "(%s, %s, %s, %s, %s, %s, %s, %s, %s)",
        (
            p1, m1, 2, 1, today_str, "09:00", "09:45", "Control de Ortodoncia & Cambio de Arcos", "En Sillón",
            p2, m2, 1, 2, today_str, "09:30", "10:15", "Profilaxis & Limpieza Ultrasónica", "En Espera",
            p3, m3, 3, 4, today_str, "10:30", "11:30", "Instrumentación Rotatoria Molar #46", "Confirmada",
            p4, m2, 1, 2, today_str, "08:15", "08:45", "Sellante de fosas molares #16 y #26", "Finalizada",
            p1, m1, 2, 1, tomorrow_str, "11:00", "11:45", "Revisión mensual de ligaduras", "Confirmada",
        ),
    )

    execute_sql(
        "INSERT INTO odontograma_piezas (paciente_id, numero_pieza, estado_clinico, notas) VALUES "
        "(%s, 17, 'caries', 'Caries oclusal grado 2'),"
        "(%s, 16, 'resina', 'Resina estética realizada'),"
        "(%s, 24, 'caries', 'Requiere obturación'),"
        "(%s, 26, 'corona', 'Corona zirconia'),"
        "(%s, 46, 'endodoncia', 'Endodoncia finalizada'),"
        "(%s, 18, 'ausente', 'Exodoncia previa')",
        (p1, p1, p1, p1, p3, p2),
    )

    execute_sql(
        "INSERT INTO planes_tratamiento (paciente_id, servicio_id, medico_id, piezas_dentales, procedimiento, sesiones_texto, estado, costo) VALUES "
        "(%s, 1, %s, '#Bimaxilar', 'Ortodoncia Metálica Bimaxilar', '18 meses (Control 4)', 'En Curso', 1200.00),"
        "(%s, 3, %s, '#17, #24', 'Obturación Resina Fotocurable (1 Sup)', '2 sesiones (30 min)', 'Pendiente', 110.00)",
        (p1, m1, p1, m2),
    )

    execute_sql(
        "INSERT INTO recetas_medicas (paciente_id, medico_id, fecha, diagnostico, medicamentos, indicaciones) VALUES "
        "(%s, %s, %s, 'Control ortodóncico bimaxilar', '1. Cera ortodóncica de alivio\\n2. Enjuague con flúor 0.05%', 'Usar cepillo interdental después de cada comida.')",
        (p1, m1, today_str),
    )

    execute_sql(
        "INSERT INTO pagos (paciente_id, concepto, monto, monto_pagado, metodo_pago, estado, fecha, folio) VALUES "
        "(%s, 'Mensualidad Ortodoncia #4', 280.00, 0.00, 'Pendiente', 'Pendiente', %s, 'FOL-1042'),"
        "(%s, 'Profilaxis & Limpieza Ultrasónica', 45.00, 45.00, 'Tarjeta', 'Pagado', %s, 'FOL-1041')",
        (p1, today_str, p4, today_str),
    )


def current_user():
    uid = session.get("user_id")
    if not uid:
        return None
    return query_one(
        "SELECT id, rol, nombre, apellidos, email, cedula_profesional, telefono, estado FROM usuarios WHERE id = %s",
        (uid,),
    )


def get_paciente_by_user(user_id):
    return query_one(
        "SELECT p.*, m.nombre AS medico_nombre, m.apellidos AS medico_apellidos "
        "FROM pacientes p LEFT JOIN medicos m ON p.medico_id = m.id WHERE p.usuario_id = %s",
        (user_id,),
    )


def get_medico_by_user(user_id):
    return query_one(
        "SELECT m.*, s.nombre AS sillon_nombre, s.area AS sillon_area "
        "FROM medicos m LEFT JOIN sillones s ON m.sillon_id = s.id WHERE m.usuario_id = %s",
        (user_id,),
    )


def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not session.get("user_id"):
            return redirect(url_for("login"))
        return fn(*args, **kwargs)

    return wrapper


def roles_required(*roles):
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            user = current_user()
            if not user:
                return redirect(url_for("login"))
            if user["rol"] not in roles:
                flash("No tienes permisos para acceder a esa sección.", "error")
                return redirect(url_for("dashboard"))
            return fn(*args, **kwargs)

        return wrapper

    return decorator




@app.route("/")
def index():
    ensure_seed_data()
    servicios_list = query_all("SELECT * FROM servicios ORDER BY id ASC")
    medicos_list = query_all(
        "SELECT m.*, s.nombre AS sillon_nombre FROM medicos m LEFT JOIN sillones s ON m.sillon_id = s.id ORDER BY m.id ASC"
    )
    return render_template("Index.html", servicios=servicios_list, medicos=medicos_list)


@app.route("/login", methods=["GET", "POST"])
def login():
    ensure_seed_data()
    if request.method == "POST":
        rol = (request.form.get("rol") or "").strip()
        correo = (request.form.get("correo") or "").strip()
        password = request.form.get("password") or ""

        user = query_one(
            "SELECT * FROM usuarios WHERE (email = %s OR cedula_profesional = %s) AND rol = %s",
            (correo, correo, rol),
        )
        if not user or not check_password_hash(user["password_hash"], password):
            flash("Credenciales inválidas o el rol seleccionado no coincide.", "error")
            return redirect(url_for("login"))

        session["user_id"] = user["id"]
        session["rol"] = user["rol"]
        session.permanent = bool(request.form.get("recordar"))
        return redirect(url_for("dashboard"))

    if session.get("user_id"):
        return redirect(url_for("dashboard"))
    return render_template("Login.html")


@app.route("/registro", methods=["POST"])
def registro_paciente():
    ensure_seed_data()
    nombre = (request.form.get("nombre") or "").strip()
    apellidos = (request.form.get("apellidos") or "").strip()
    email = (request.form.get("email") or "").strip().lower()
    telefono = (request.form.get("telefono") or "").strip()
    edad = int(request.form.get("edad") or 25)
    sexo = request.form.get("sexo") or "Femenino"
    alergias = (request.form.get("alergias") or "Ninguna conocida").strip()
    password = request.form.get("password") or ""

    if not nombre or not apellidos or not email or len(password) < 8:
        flash("Completa todos los campos y usa una contraseña de al menos 8 caracteres.", "error")
        return redirect(url_for("login", modo="registro"))

    if query_one("SELECT id FROM usuarios WHERE email = %s", (email,)):
        flash("Ese correo electrónico ya está registrado.", "error")
        return redirect(url_for("login", modo="registro"))

    uid = execute_sql(
        "INSERT INTO usuarios (rol, nombre, apellidos, email, telefono, password_hash, estado) "
        "VALUES ('paciente', %s, %s, %s, %s, %s, 'Activo')",
        (nombre, apellidos, email, telefono, generate_password_hash(password)),
    )

    exp = f"#OD-{4500 + uid}"
    first_med = query_one("SELECT id FROM medicos ORDER BY id ASC LIMIT 1")
    execute_sql(
        "INSERT INTO pacientes (usuario_id, expediente, nombre, apellidos, email, telefono, edad, sexo, alergias, medico_id) "
        "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
        (uid, exp, nombre, apellidos, email, telefono, edad, sexo, alergias, first_med["id"] if first_med else None),
    )

    session["user_id"] = uid
    session["rol"] = "paciente"
    flash(f"Expediente {exp} creado correctamente. ¡Bienvenido a DentalClinic!", "success")
    return redirect(url_for("dashboard"))


@app.route("/recuperar-password", methods=["POST"])
def recuperar_password():
    email = (request.form.get("email") or "").strip().lower()
    telefono = (request.form.get("telefono") or "").strip()
    new_password = request.form.get("new_password") or ""

    if len(new_password) < 8:
        flash("La nueva contraseña debe tener al menos 8 caracteres.", "error")
        return redirect(url_for("login"))

    user = query_one("SELECT id FROM usuarios WHERE email = %s AND telefono = %s", (email, telefono))
    if not user:
        flash("No coincide el correo con el teléfono registrado.", "error")
        return redirect(url_for("login"))

    execute_sql("UPDATE usuarios SET password_hash = %s WHERE id = %s", (generate_password_hash(new_password), user["id"]))
    flash("Contraseña restablecida. Ya puedes iniciar sesión.", "success")
    return redirect(url_for("login"))


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))




@app.route("/dashboard")
@login_required
def dashboard():
    user = current_user()
    if not user:
        session.clear()
        return redirect(url_for("login"))

    today_str = datetime.date.today().isoformat()

    if user["rol"] == "admin":
        sillones = query_all(
            "SELECT s.*, CONCAT(m.nombre, ' ', m.apellidos) AS medico_nombre "
            "FROM sillones s LEFT JOIN medicos m ON s.medico_actual_id = m.id ORDER BY s.id ASC"
        )
        citas_hoy = query_all(
            "SELECT c.*, p.nombre AS paciente_nombre, p.apellidos AS paciente_apellidos, p.expediente, p.telefono AS paciente_telefono, "
            "m.nombre AS medico_nombre, m.apellidos AS medico_apellidos, s.nombre AS sillon_nombre "
            "FROM citas c "
            "JOIN pacientes p ON c.paciente_id = p.id "
            "JOIN medicos m ON c.medico_id = m.id "
            "JOIN sillones s ON c.sillon_id = s.id "
            "WHERE c.fecha = %s ORDER BY c.hora_inicio ASC",
            (today_str,),
        )
        pacientes = query_all("SELECT * FROM pacientes ORDER BY id DESC")
        medicos = query_all("SELECT * FROM medicos ORDER BY id ASC")
        pagos_sum = query_one("SELECT COALESCE(SUM(monto_pagado),0) AS pagado, COALESCE(SUM(monto - monto_pagado),0) AS pendiente FROM pagos")
        ocupados = sum(1 for s in sillones if s["estado"] == "Ocupado")
        ocupacion_pct = int(round((ocupados / len(sillones)) * 100)) if sillones else 0
        medicos_activos = sum(1 for m in medicos if m["estado"] in ("En Consulta", "Disponible", "De Guardia"))
        medicos_guardia = sum(1 for m in medicos if m["estado"] == "De Guardia")

        demanda_rows = query_all(
            "SELECT m.especialidad, COUNT(c.id) AS total "
            "FROM citas c JOIN medicos m ON c.medico_id = m.id "
            "GROUP BY m.especialidad ORDER BY total DESC"
        )
        total_citas_all = sum(r["total"] for r in demanda_rows) or 1
        demanda = [
            {"especialidad": r["especialidad"], "total": r["total"], "pct": int(round((r["total"] / total_citas_all) * 100))}
            for r in demanda_rows
        ]

        return render_template(
            "DashboardAdmin.html",
            user=user,
            today=today_str,
            sillones=sillones,
            citas_hoy=citas_hoy,
            total_pacientes=len(pacientes),
            ingresos_total=float(pagos_sum["pagado"]),
            saldo_pendiente=float(pagos_sum["pendiente"]),
            ocupacion_pct=ocupacion_pct,
            medicos_activos=medicos_activos,
            medicos_total=len(medicos),
            medicos_guardia=medicos_guardia,
            demanda=demanda,
            pacientes=pacientes,
            medicos=medicos,
        )

    if user["rol"] == "doctor":
        medico = get_medico_by_user(user["id"])
        med_id = medico["id"] if medico else 0
        citas_hoy = query_all(
            "SELECT c.*, p.nombre AS paciente_nombre, p.apellidos AS paciente_apellidos, p.expediente, p.edad AS paciente_edad, p.alergias AS paciente_alergias, "
            "s.nombre AS sillon_nombre "
            "FROM citas c JOIN pacientes p ON c.paciente_id = p.id JOIN sillones s ON c.sillon_id = s.id "
            "WHERE c.medico_id = %s AND c.fecha = %s ORDER BY c.hora_inicio ASC",
            (med_id, today_str),
        )
        citas_atendidas = sum(1 for c in citas_hoy if c["estado"] == "Finalizada")
        citas_pendientes = sum(1 for c in citas_hoy if c["estado"] in ("Confirmada", "En Espera", "En Sillón"))
        paciente_actual = next((c for c in citas_hoy if c["estado"] == "En Sillón"), None) or next(
            (c for c in citas_hoy if c["estado"] in ("En Espera", "Confirmada")), None
        )
        planes_cnt = query_one("SELECT COUNT(*) AS total FROM planes_tratamiento WHERE medico_id = %s AND estado != 'Completado'", (med_id,))
        pacientes = query_all("SELECT * FROM pacientes ORDER BY nombre ASC")

        return render_template(
            "Medico.html",
            user=user,
            today=today_str,
            medico=medico,
            citas_hoy=citas_hoy,
            citas_atendidas=citas_atendidas,
            citas_pendientes=citas_pendientes,
            tratamientos_activos=planes_cnt["total"] if planes_cnt else 0,
            paciente_actual=paciente_actual,
            pacientes=pacientes,
        )

    
    paciente = get_paciente_by_user(user["id"])
    pac_id = paciente["id"] if paciente else 0
    citas_pac = query_all(
        "SELECT c.*, m.nombre AS medico_nombre, m.apellidos AS medico_apellidos, s.nombre AS sillon_nombre "
        "FROM citas c JOIN medicos m ON c.medico_id = m.id JOIN sillones s ON c.sillon_id = s.id "
        "WHERE c.paciente_id = %s ORDER BY c.fecha DESC, c.hora_inicio DESC",
        (pac_id,),
    )
    proxima_cita = next(
        (c for c in sorted(citas_pac, key=lambda x: (x["fecha"], x["hora_inicio"])) if c["estado"] in ("Confirmada", "En Espera", "En Sillón")),
        None,
    )
    piezas_row = query_one(
        "SELECT COUNT(*) AS total FROM odontograma_piezas WHERE paciente_id = %s AND estado_clinico != 'sano'",
        (pac_id,),
    )
    pagos_row = query_one(
        "SELECT COALESCE(SUM(monto - monto_pagado),0) AS saldo, SUM(CASE WHEN estado != 'Pagado' THEN 1 ELSE 0 END) AS pendientes "
        "FROM pagos WHERE paciente_id = %s",
        (pac_id,),
    )
    return render_template(
        "DashboardPaciente.html",
        user=user,
        today=today_str,
        paciente=paciente,
        proxima_cita=proxima_cita,
        piezas_restauradas=piezas_row["total"] if piezas_row else 0,
        saldo_pendiente=float(pagos_row["saldo"] or 0),
        pagos_pendientes=int(pagos_row["pendientes"] or 0),
        historial=citas_pac,
    )


@app.route("/pacientes")
@roles_required("admin", "doctor")
def gestion_pacientes():
    user = current_user()
    pacientes = query_all(
        "SELECT p.*, m.nombre AS medico_nombre, m.apellidos AS medico_apellidos "
        "FROM pacientes p LEFT JOIN medicos m ON p.medico_id = m.id ORDER BY p.id DESC"
    )
    medicos = query_all("SELECT * FROM medicos ORDER BY nombre ASC")
    return render_template(
        "GestionPacientes.html",
        user=user,
        today=datetime.date.today().isoformat(),
        pacientes=pacientes,
        medicos=medicos,
    )


@app.route("/pacientes/crear", methods=["POST"])
@roles_required("admin", "doctor")
def crear_paciente():
    nombre = (request.form.get("nombre") or "").strip()
    apellidos = (request.form.get("apellidos") or "").strip()
    email = (request.form.get("email") or "").strip()
    telefono = (request.form.get("telefono") or "").strip()
    edad = int(request.form.get("edad") or 25)
    sexo = request.form.get("sexo") or "Femenino"
    tratamiento = (request.form.get("tratamiento_principal") or "Valoración Inicial").strip()
    estado = request.form.get("estado") or "En Tratamiento"
    medico_id = request.form.get("medico_id") or None
    alergias = (request.form.get("alergias") or "Ninguna conocida").strip()

    if not nombre or not apellidos or not email:
        flash("Nombre, apellidos y correo son obligatorios.", "error")
        return redirect(url_for("gestion_pacientes"))

    count_row = query_one("SELECT COALESCE(MAX(id), 0) AS mx FROM pacientes")
    exp = f"#OD-{4500 + (count_row['mx'] if count_row else 1) + 1}"

    execute_sql(
        "INSERT INTO pacientes (expediente, nombre, apellidos, email, telefono, edad, sexo, alergias, tratamiento_principal, medico_id, estado) "
        "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
        (exp, nombre, apellidos, email, telefono, edad, sexo, alergias, tratamiento, medico_id or None, estado),
    )
    flash(f"Paciente {nombre} {apellidos} ({exp}) registrado.", "success")
    return redirect(url_for("gestion_pacientes"))


@app.route("/pacientes/editar/<int:paciente_id>", methods=["POST"])
@roles_required("admin", "doctor")
def editar_paciente(paciente_id):
    nombre = (request.form.get("nombre") or "").strip()
    apellidos = (request.form.get("apellidos") or "").strip()
    email = (request.form.get("email") or "").strip()
    telefono = (request.form.get("telefono") or "").strip()
    edad = int(request.form.get("edad") or 25)
    sexo = request.form.get("sexo") or "Femenino"
    tratamiento = (request.form.get("tratamiento_principal") or "Valoración Inicial").strip()
    estado = request.form.get("estado") or "En Tratamiento"
    medico_id = request.form.get("medico_id") or None
    alergias = (request.form.get("alergias") or "Ninguna conocida").strip()

    execute_sql(
        "UPDATE pacientes SET nombre=%s, apellidos=%s, email=%s, telefono=%s, edad=%s, sexo=%s, "
        "tratamiento_principal=%s, estado=%s, medico_id=%s, alergias=%s WHERE id=%s",
        (nombre, apellidos, email, telefono, edad, sexo, tratamiento, estado, medico_id or None, alergias, paciente_id),
    )
    flash("Expediente del paciente actualizado.", "success")
    return redirect(url_for("gestion_pacientes"))


@app.route("/pacientes/eliminar/<int:paciente_id>", methods=["POST"])
@roles_required("admin")
def eliminar_paciente(paciente_id):
    execute_sql("DELETE FROM pacientes WHERE id = %s", (paciente_id,))
    flash("Expediente eliminado correctamente.", "success")
    return redirect(url_for("gestion_pacientes"))


@app.route("/pacientes/<int:paciente_id>/expediente")
@roles_required("admin", "doctor")
def expediente_paciente(paciente_id):
    user = current_user()
    paciente = query_one("SELECT * FROM pacientes WHERE id = %s", (paciente_id,))
    if not paciente:
        flash("Expediente no encontrado.", "error")
        return redirect(url_for("gestion_pacientes"))

    citas_pac = query_all(
        "SELECT c.*, m.nombre AS medico_nombre, m.apellidos AS medico_apellidos "
        "FROM citas c JOIN medicos m ON c.medico_id = m.id WHERE c.paciente_id = %s ORDER BY c.fecha DESC",
        (paciente_id,),
    )
    odontograma = query_all(
        "SELECT * FROM odontograma_piezas WHERE paciente_id = %s AND estado_clinico != 'sano' ORDER BY numero_pieza ASC",
        (paciente_id,),
    )
    recetas = query_all("SELECT * FROM recetas_medicas WHERE paciente_id = %s ORDER BY fecha DESC", (paciente_id,))
    pagos = query_all("SELECT * FROM pagos WHERE paciente_id = %s ORDER BY fecha DESC", (paciente_id,))

    return render_template(
        "Expediente.html",
        user=user,
        paciente=paciente,
        citas_pac=citas_pac,
        odontograma=odontograma,
        recetas=recetas,
        pagos=pagos,
    )




@app.route("/medicos")
@roles_required("admin", "doctor")
def gestion_medicos():
    user = current_user()
    medicos = query_all(
        "SELECT m.*, s.nombre AS sillon_nombre FROM medicos m LEFT JOIN sillones s ON m.sillon_id = s.id ORDER BY m.id ASC"
    )
    sillones = query_all("SELECT * FROM sillones ORDER BY id ASC")
    return render_template(
        "GestionMedicos.html",
        user=user,
        today=datetime.date.today().isoformat(),
        medicos=medicos,
        sillones=sillones,
    )


@app.route("/medicos/crear", methods=["POST"])
@roles_required("admin")
def crear_medico():
    nombre = (request.form.get("nombre") or "").strip()
    apellidos = (request.form.get("apellidos") or "").strip()
    cedula = (request.form.get("cedula") or "").strip()
    especialidad = (request.form.get("especialidad") or "").strip()
    email = (request.form.get("email") or "").strip().lower()
    telefono = (request.form.get("telefono") or "").strip()
    sillon_id = request.form.get("sillon_id") or None
    turno = (request.form.get("turno") or "Matutino").strip()
    dias = (request.form.get("dias_atencion") or "Lunes a Viernes").strip()
    estado = request.form.get("estado") or "Disponible"
    password = request.form.get("password") or "Doctor2026!"

    if query_one("SELECT id FROM usuarios WHERE email = %s", (email,)):
        flash("Ese correo institucional ya pertenece a otro usuario.", "error")
        return redirect(url_for("gestion_medicos"))

    uid = execute_sql(
        "INSERT INTO usuarios (rol, nombre, apellidos, email, cedula_profesional, telefono, password_hash, estado) "
        "VALUES ('doctor', %s, %s, %s, %s, %s, %s, 'Activo')",
        (nombre, apellidos, email, cedula, telefono, generate_password_hash(password)),
    )
    execute_sql(
        "INSERT INTO medicos (usuario_id, nombre, apellidos, cedula, especialidad, email, telefono, sillon_id, turno, dias_atencion, estado) "
        "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
        (uid, nombre, apellidos, cedula, especialidad, email, telefono, sillon_id or None, turno, dias, estado),
    )
    flash(f"Odontólogo {nombre} {apellidos} registrado.", "success")
    return redirect(url_for("gestion_medicos"))


@app.route("/medicos/editar/<int:medico_id>", methods=["POST"])
@roles_required("admin")
def editar_medico(medico_id):
    nombre = (request.form.get("nombre") or "").strip()
    apellidos = (request.form.get("apellidos") or "").strip()
    cedula = (request.form.get("cedula") or "").strip()
    especialidad = (request.form.get("especialidad") or "").strip()
    email = (request.form.get("email") or "").strip().lower()
    telefono = (request.form.get("telefono") or "").strip()
    sillon_id = request.form.get("sillon_id") or None
    turno = (request.form.get("turno") or "Matutino").strip()
    dias = (request.form.get("dias_atencion") or "Lunes a Viernes").strip()
    estado = request.form.get("estado") or "Disponible"

    med = query_one("SELECT usuario_id FROM medicos WHERE id = %s", (medico_id,))
    execute_sql(
        "UPDATE medicos SET nombre=%s, apellidos=%s, cedula=%s, especialidad=%s, email=%s, telefono=%s, "
        "sillon_id=%s, turno=%s, dias_atencion=%s, estado=%s WHERE id=%s",
        (nombre, apellidos, cedula, especialidad, email, telefono, sillon_id or None, turno, dias, estado, medico_id),
    )
    if med and med["usuario_id"]:
        execute_sql(
            "UPDATE usuarios SET nombre=%s, apellidos=%s, email=%s, cedula_profesional=%s, telefono=%s WHERE id=%s",
            (nombre, apellidos, email, cedula, telefono, med["usuario_id"]),
        )
    flash("Datos del odontólogo actualizados.", "success")
    return redirect(url_for("gestion_medicos"))


@app.route("/medicos/eliminar/<int:medico_id>", methods=["POST"])
@roles_required("admin")
def eliminar_medico(medico_id):
    med = query_one("SELECT usuario_id FROM medicos WHERE id = %s", (medico_id,))
    execute_sql("DELETE FROM medicos WHERE id = %s", (medico_id,))
    if med and med["usuario_id"]:
        execute_sql("DELETE FROM usuarios WHERE id = %s", (med["usuario_id"],))
    flash("Odontólogo eliminado del directorio.", "success")
    return redirect(url_for("gestion_medicos"))




@app.route("/citas")
@login_required
def citas():
    user = current_user()
    fecha_sel = request.args.get("fecha") or datetime.date.today().isoformat()
    try:
        dt = datetime.date.fromisoformat(fecha_sel)
    except ValueError:
        dt = datetime.date.today()
        fecha_sel = dt.isoformat()

    fecha_prev = (dt - datetime.timedelta(days=1)).isoformat()
    fecha_next = (dt + datetime.timedelta(days=1)).isoformat()
    vista = request.args.get("vista") or ("lista" if user["rol"] == "paciente" else "sillon")

    sillones = query_all("SELECT * FROM sillones ORDER BY id ASC")
    medicos = query_all("SELECT * FROM medicos ORDER BY id ASC")
    pacientes = query_all("SELECT * FROM pacientes ORDER BY nombre ASC")

    paciente_actual_id = None
    if user["rol"] == "paciente":
        pac = get_paciente_by_user(user["id"])
        paciente_actual_id = pac["id"] if pac else 0
        citas_dia = query_all(
            "SELECT c.*, p.nombre AS paciente_nombre, p.apellidos AS paciente_apellidos, p.expediente, "
            "m.nombre AS medico_nombre, m.apellidos AS medico_apellidos, s.nombre AS sillon_nombre "
            "FROM citas c JOIN pacientes p ON c.paciente_id = p.id JOIN medicos m ON c.medico_id = m.id JOIN sillones s ON c.sillon_id = s.id "
            "WHERE c.paciente_id = %s AND c.fecha = %s ORDER BY c.hora_inicio ASC",
            (paciente_actual_id, fecha_sel),
        )
        citas_todas = query_all(
            "SELECT c.*, p.nombre AS paciente_nombre, p.apellidos AS paciente_apellidos, p.expediente, "
            "m.nombre AS medico_nombre, m.apellidos AS medico_apellidos, s.nombre AS sillon_nombre "
            "FROM citas c JOIN pacientes p ON c.paciente_id = p.id JOIN medicos m ON c.medico_id = m.id JOIN sillones s ON c.sillon_id = s.id "
            "WHERE c.paciente_id = %s ORDER BY c.fecha DESC, c.hora_inicio ASC",
            (paciente_actual_id,),
        )
    else:
        citas_dia = query_all(
            "SELECT c.*, p.nombre AS paciente_nombre, p.apellidos AS paciente_apellidos, p.expediente, "
            "m.nombre AS medico_nombre, m.apellidos AS medico_apellidos, s.nombre AS sillon_nombre "
            "FROM citas c JOIN pacientes p ON c.paciente_id = p.id JOIN medicos m ON c.medico_id = m.id JOIN sillones s ON c.sillon_id = s.id "
            "WHERE c.fecha = %s ORDER BY c.hora_inicio ASC",
            (fecha_sel,),
        )
        citas_todas = query_all(
            "SELECT c.*, p.nombre AS paciente_nombre, p.apellidos AS paciente_apellidos, p.expediente, "
            "m.nombre AS medico_nombre, m.apellidos AS medico_apellidos, s.nombre AS sillon_nombre "
            "FROM citas c JOIN pacientes p ON c.paciente_id = p.id JOIN medicos m ON c.medico_id = m.id JOIN sillones s ON c.sillon_id = s.id "
            "ORDER BY c.fecha DESC, c.hora_inicio ASC LIMIT 100"
        )

    return render_template(
        "Citas.html",
        user=user,
        fecha_sel=fecha_sel,
        fecha_prev=fecha_prev,
        fecha_next=fecha_next,
        vista=vista,
        sillones=sillones,
        medicos=medicos,
        pacientes=pacientes,
        paciente_actual_id=paciente_actual_id,
        citas_dia=citas_dia,
        citas_todas=citas_todas,
    )


@app.route("/citas/crear", methods=["POST"])
@login_required
def crear_cita():
    user = current_user()
    paciente_id = request.form.get("paciente_id")
    if user["rol"] == "paciente":
        pac = get_paciente_by_user(user["id"])
        paciente_id = pac["id"] if pac else None

    medico_id = request.form.get("medico_id")
    sillon_id = request.form.get("sillon_id")
    fecha = request.form.get("fecha") or datetime.date.today().isoformat()
    hora_inicio = request.form.get("hora_inicio") or "10:00"
    hora_fin = add_minutes_hhmm(hora_inicio, 45)
    motivo = (request.form.get("motivo") or "Consulta Dental").strip()

    if not paciente_id or not medico_id or not sillon_id:
        flash("Faltan datos obligatorios para agendar la cita.", "error")
        return redirect(request.referrer or url_for("citas"))

    conflicto = query_one(
        "SELECT id FROM citas WHERE sillon_id = %s AND fecha = %s AND hora_inicio = %s AND estado != 'Cancelada'",
        (sillon_id, fecha, hora_inicio),
    )
    if conflicto:
        flash("El sillón seleccionado ya tiene una cita programada en esa fecha y hora.", "error")
        return redirect(url_for("citas", fecha=fecha))

    execute_sql(
        "INSERT INTO citas (paciente_id, medico_id, sillon_id, fecha, hora_inicio, hora_fin, motivo, estado) "
        "VALUES (%s, %s, %s, %s, %s, %s, %s, 'Confirmada')",
        (paciente_id, medico_id, sillon_id, fecha, hora_inicio, hora_fin, motivo),
    )
    flash("Cita agendada correctamente.", "success")
    return redirect(url_for("citas", fecha=fecha))


@app.route("/citas/editar/<int:cita_id>", methods=["POST"])
@login_required
def editar_cita(cita_id):
    user = current_user()
    cita = query_one("SELECT * FROM citas WHERE id = %s", (cita_id,))
    if not cita:
        flash("Cita no encontrada.", "error")
        return redirect(url_for("citas"))

    if user["rol"] == "paciente":
        pac = get_paciente_by_user(user["id"])
        if not pac or cita["paciente_id"] != pac["id"]:
            flash("No puedes modificar citas de otro paciente.", "error")
            return redirect(url_for("dashboard"))

    motivo = (request.form.get("motivo") or cita["motivo"]).strip()
    fecha = request.form.get("fecha") or cita["fecha"]
    hora_inicio = request.form.get("hora_inicio") or cita["hora_inicio"]
    hora_fin = add_minutes_hhmm(hora_inicio, 45)
    medico_id = request.form.get("medico_id") or cita["medico_id"]
    sillon_id = request.form.get("sillon_id") or cita["sillon_id"]
    estado = request.form.get("estado") or cita["estado"]
    if estado not in VALID_APPT_STATES:
        estado = cita["estado"]

    execute_sql(
        "UPDATE citas SET motivo=%s, fecha=%s, hora_inicio=%s, hora_fin=%s, medico_id=%s, sillon_id=%s, estado=%s WHERE id=%s",
        (motivo, fecha, hora_inicio, hora_fin, medico_id, sillon_id, estado, cita_id),
    )
    flash("Cita actualizada correctamente.", "success")
    return redirect(request.referrer or url_for("citas", fecha=fecha))


@app.route("/citas/estado/<int:cita_id>", methods=["POST"])
@login_required
def actualizar_estado_cita(cita_id):
    user = current_user()
    cita = query_one("SELECT * FROM citas WHERE id = %s", (cita_id,))
    if not cita:
        return redirect(url_for("dashboard"))

    nuevo_estado = request.form.get("estado")
    if nuevo_estado not in VALID_APPT_STATES:
        return redirect(request.referrer or url_for("dashboard"))

    if user["rol"] == "paciente":
        pac = get_paciente_by_user(user["id"])
        if not pac or cita["paciente_id"] != pac["id"] or nuevo_estado not in ("En Espera", "Cancelada"):
            flash("Acción no permitida para esta cita.", "error")
            return redirect(url_for("dashboard"))

    execute_sql("UPDATE citas SET estado = %s WHERE id = %s", (nuevo_estado, cita_id))
    flash(f"Estado de cita actualizado a {nuevo_estado}.", "success")
    return redirect(request.referrer or url_for("dashboard"))


@app.route("/citas/finalizar-cobrar/<int:cita_id>", methods=["POST"])
@roles_required("admin", "doctor")
def finalizar_y_cobrar(cita_id):
    cita = query_one("SELECT * FROM citas WHERE id = %s", (cita_id,))
    if not cita:
        return redirect(url_for("dashboard"))

    execute_sql("UPDATE citas SET estado = 'Finalizada' WHERE id = %s", (cita_id,))
    folio = f"FOL-{1100 + cita_id}"
    execute_sql(
        "INSERT INTO pagos (paciente_id, concepto, monto, monto_pagado, metodo_pago, estado, fecha, folio) "
        "VALUES (%s, %s, %s, %s, 'Pendiente', 'Pendiente', %s, %s)",
        (cita["paciente_id"], f"Honorarios: {cita['motivo']}", 55.00, 0.00, datetime.date.today().isoformat(), folio),
    )
    flash(f"Consulta finalizada y cargo {folio} enviado a Caja.", "success")
    return redirect(url_for("dashboard"))


@app.route("/citas/eliminar/<int:cita_id>", methods=["POST"])
@login_required
def eliminar_cita(cita_id):
    user = current_user()
    cita = query_one("SELECT * FROM citas WHERE id = %s", (cita_id,))
    if cita and user["rol"] == "paciente":
        pac = get_paciente_by_user(user["id"])
        if not pac or cita["paciente_id"] != pac["id"]:
            flash("No autorizado.", "error")
            return redirect(url_for("citas"))

    execute_sql("DELETE FROM citas WHERE id = %s", (cita_id,))
    flash("Cita eliminada.", "success")
    return redirect(request.referrer or url_for("citas"))


@app.route("/sillones/estado/<int:sillon_id>", methods=["POST"])
@roles_required("admin", "doctor")
def actualizar_sillon(sillon_id):
    estado = request.form.get("estado")
    if estado in VALID_CHAIR_STATES:
        execute_sql("UPDATE sillones SET estado = %s WHERE id = %s", (estado, sillon_id))
        flash("Estado del sillón actualizado.", "success")
    return redirect(request.referrer or url_for("dashboard"))




@app.route("/servicios")
@login_required
def servicios():
    user = current_user()
    pacientes = query_all("SELECT * FROM pacientes ORDER BY nombre ASC")
    if user["rol"] == "paciente":
        paciente = get_paciente_by_user(user["id"])
    else:
        pid = request.args.get("paciente_id", type=int)
        paciente = query_one(
            "SELECT p.*, m.nombre AS medico_nombre FROM pacientes p LEFT JOIN medicos m ON p.medico_id = m.id WHERE p.id = %s",
            (pid,),
        ) if pid else (query_one("SELECT p.*, m.nombre AS medico_nombre FROM pacientes p LEFT JOIN medicos m ON p.medico_id = m.id ORDER BY p.id ASC LIMIT 1"))

    odontograma_map = {}
    planes = []
    total_presupuesto = 0.0

    if paciente:
        piezas = query_all("SELECT numero_pieza, estado_clinico FROM odontograma_piezas WHERE paciente_id = %s", (paciente["id"],))
        odontograma_map = {int(row["numero_pieza"]): row["estado_clinico"] for row in piezas}
        planes = query_all(
            "SELECT pl.*, m.nombre AS medico_nombre, m.apellidos AS medico_apellidos "
            "FROM planes_tratamiento pl LEFT JOIN medicos m ON pl.medico_id = m.id "
            "WHERE pl.paciente_id = %s ORDER BY pl.id DESC",
            (paciente["id"],),
        )
        total_presupuesto = sum(float(pl["costo"]) for pl in planes)

    catalogo_servicios = query_all("SELECT * FROM servicios ORDER BY id ASC")
    medicos = query_all("SELECT * FROM medicos ORDER BY nombre ASC")

    return render_template(
        "Servicios.html",
        user=user,
        today=datetime.date.today().isoformat(),
        pacientes=pacientes,
        paciente=paciente,
        odontograma_map=odontograma_map,
        catalogo_servicios=catalogo_servicios,
        medicos=medicos,
        planes=planes,
        total_presupuesto=total_presupuesto,
    )


@app.route("/odontograma/guardar", methods=["POST"])
@roles_required("admin", "doctor")
def guardar_odontograma():
    paciente_id = request.form.get("paciente_id", type=int)
    raw = request.form.get("marcas_json") or "{}"
    try:
        marcas = json.loads(raw)
    except Exception:
        marcas = {}

    if not paciente_id:
        return redirect(url_for("servicios"))

    execute_sql("DELETE FROM odontograma_piezas WHERE paciente_id = %s", (paciente_id,))
    for pieza_str, estado in marcas.items():
        if estado in VALID_ODONTO_STATES and estado != "sano":
            execute_sql(
                "INSERT INTO odontograma_piezas (paciente_id, numero_pieza, estado_clinico) VALUES (%s, %s, %s)",
                (paciente_id, int(pieza_str), estado),
            )
    flash("Diagnóstico del odontograma guardado en MySQL.", "success")
    return redirect(url_for("servicios", paciente_id=paciente_id))


@app.route("/servicios/crear", methods=["POST"])
@roles_required("admin")
def crear_servicio():
    codigo = (request.form.get("codigo") or "").strip().upper()
    nombre = (request.form.get("nombre") or "").strip()
    especialidad = (request.form.get("especialidad") or "").strip()
    duracion = (request.form.get("duracion_texto") or "").strip()
    precio = float(request.form.get("precio") or 0)
    descripcion = (request.form.get("descripcion") or "").strip()

    execute_sql(
        "INSERT INTO servicios (codigo, nombre, especialidad, duracion_texto, precio, descripcion) VALUES (%s, %s, %s, %s, %s, %s)",
        (codigo, nombre, especialidad, duracion, precio, descripcion),
    )
    flash(f"Servicio {nombre} agregado al arancel.", "success")
    return redirect(url_for("servicios"))


@app.route("/planes/agregar", methods=["POST"])
@roles_required("admin", "doctor")
def agregar_plan():
    paciente_id = request.form.get("paciente_id", type=int)
    servicio_id = request.form.get("servicio_id", type=int)
    medico_id = request.form.get("medico_id", type=int)
    piezas = (request.form.get("piezas_dentales") or "#General").strip()
    sesiones = (request.form.get("sesiones_texto") or "1 sesión").strip()
    estado = request.form.get("estado") or "Pendiente"
    costo = float(request.form.get("costo") or 0)

    svc = query_one("SELECT nombre FROM servicios WHERE id = %s", (servicio_id,))
    procedimiento = svc["nombre"] if svc else "Procedimiento Dental"

    execute_sql(
        "INSERT INTO planes_tratamiento (paciente_id, servicio_id, medico_id, piezas_dentales, procedimiento, sesiones_texto, estado, costo) "
        "VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
        (paciente_id, servicio_id, medico_id, piezas, procedimiento, sesiones, estado, costo),
    )
    flash("Tratamiento agregado al plan clínico.", "success")
    return redirect(url_for("servicios", paciente_id=paciente_id))


@app.route("/planes/actualizar/<int:plan_id>", methods=["POST"])
@roles_required("admin", "doctor")
def actualizar_plan(plan_id):
    estado = request.form.get("estado")
    plan = query_one("SELECT paciente_id FROM planes_tratamiento WHERE id = %s", (plan_id,))
    if estado in VALID_PLAN_STATES:
        execute_sql("UPDATE planes_tratamiento SET estado = %s WHERE id = %s", (estado, plan_id))
        flash("Estado del plan actualizado.", "success")
    return redirect(url_for("servicios", paciente_id=plan["paciente_id"] if plan else None))


@app.route("/planes/eliminar/<int:plan_id>", methods=["POST"])
@roles_required("admin", "doctor")
def eliminar_plan(plan_id):
    plan = query_one("SELECT paciente_id FROM planes_tratamiento WHERE id = %s", (plan_id,))
    execute_sql("DELETE FROM planes_tratamiento WHERE id = %s", (plan_id,))
    flash("Procedimiento eliminado del plan.", "success")
    return redirect(url_for("servicios", paciente_id=plan["paciente_id"] if plan else None))




@app.route("/recetas-pagos")
@login_required
def recetas_pagos():
    user = current_user()
    if user["rol"] == "paciente":
        pac = get_paciente_by_user(user["id"])
        pac_id = pac["id"] if pac else 0
        recetas = query_all(
            "SELECT r.*, p.nombre AS paciente_nombre, p.apellidos AS paciente_apellidos, p.expediente, "
            "m.nombre AS medico_nombre, m.apellidos AS medico_apellidos "
            "FROM recetas_medicas r JOIN pacientes p ON r.paciente_id = p.id JOIN medicos m ON r.medico_id = m.id "
            "WHERE r.paciente_id = %s ORDER BY r.fecha DESC, r.id DESC",
            (pac_id,),
        )
        pagos = query_all(
            "SELECT pg.*, p.nombre AS paciente_nombre, p.apellidos AS paciente_apellidos "
            "FROM pagos pg JOIN pacientes p ON pg.paciente_id = p.id WHERE pg.paciente_id = %s ORDER BY pg.fecha DESC, pg.id DESC",
            (pac_id,),
        )
        pacientes = []
    else:
        recetas = query_all(
            "SELECT r.*, p.nombre AS paciente_nombre, p.apellidos AS paciente_apellidos, p.expediente, "
            "m.nombre AS medico_nombre, m.apellidos AS medico_apellidos "
            "FROM recetas_medicas r JOIN pacientes p ON r.paciente_id = p.id JOIN medicos m ON r.medico_id = m.id "
            "ORDER BY r.fecha DESC, r.id DESC"
        )
        pagos = query_all(
            "SELECT pg.*, p.nombre AS paciente_nombre, p.apellidos AS paciente_apellidos "
            "FROM pagos pg JOIN pacientes p ON pg.paciente_id = p.id ORDER BY pg.fecha DESC, pg.id DESC"
        )
        pacientes = query_all("SELECT * FROM pacientes ORDER BY nombre ASC")

    total_recaudado = sum(float(pg["monto_pagado"]) for pg in pagos)
    total_pendiente = sum(max(0.0, float(pg["monto"]) - float(pg["monto_pagado"])) for pg in pagos)

    return render_template(
        "RecetasPagos.html",
        user=user,
        today=datetime.date.today().isoformat(),
        recetas=recetas,
        pagos=pagos,
        pacientes=pacientes,
        total_recaudado=total_recaudado,
        total_pendiente=total_pendiente,
    )


@app.route("/recetas/crear", methods=["POST"])
@roles_required("admin", "doctor")
def crear_receta():
    user = current_user()
    paciente_id = request.form.get("paciente_id", type=int)
    diagnostico = (request.form.get("diagnostico") or "").strip()
    medicamentos = (request.form.get("medicamentos") or "").strip()
    indicaciones = (request.form.get("indicaciones") or "").strip()

    med = get_medico_by_user(user["id"]) if user["rol"] == "doctor" else query_one("SELECT id FROM medicos ORDER BY id ASC LIMIT 1")
    medico_id = med["id"] if med else 1

    execute_sql(
        "INSERT INTO recetas_medicas (paciente_id, medico_id, fecha, diagnostico, medicamentos, indicaciones) "
        "VALUES (%s, %s, %s, %s, %s, %s)",
        (paciente_id, medico_id, datetime.date.today().isoformat(), diagnostico, medicamentos, indicaciones),
    )
    flash("Receta médica emitida correctamente.", "success")
    return redirect(request.referrer or url_for("recetas_pagos"))


@app.route("/recetas/eliminar/<int:receta_id>", methods=["POST"])
@roles_required("admin", "doctor")
def eliminar_receta(receta_id):
    execute_sql("DELETE FROM recetas_medicas WHERE id = %s", (receta_id,))
    flash("Receta eliminada.", "success")
    return redirect(url_for("recetas_pagos"))


@app.route("/pagos/crear", methods=["POST"])
@roles_required("admin", "doctor")
def crear_pago():
    paciente_id = request.form.get("paciente_id", type=int)
    concepto = (request.form.get("concepto") or "").strip()
    monto = float(request.form.get("monto") or 0)
    monto_pagado = float(request.form.get("monto_pagado") or 0)
    metodo_pago = request.form.get("metodo_pago") or "Efectivo"

    if monto_pagado >= monto and monto > 0:
        estado = "Pagado"
        monto_pagado = monto
    elif monto_pagado > 0:
        estado = "Parcial"
    else:
        estado = "Pendiente"

    count_row = query_one("SELECT COALESCE(MAX(id), 0) AS mx FROM pagos")
    folio = f"FOL-{1200 + (count_row['mx'] if count_row else 1)}"

    execute_sql(
        "INSERT INTO pagos (paciente_id, concepto, monto, monto_pagado, metodo_pago, estado, fecha, folio) "
        "VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
        (paciente_id, concepto, monto, monto_pagado, metodo_pago, estado, datetime.date.today().isoformat(), folio),
    )
    flash(f"Movimiento {folio} registrado en caja.", "success")
    return redirect(url_for("recetas_pagos"))


@app.route("/pagos/abonar/<int:pago_id>", methods=["POST"])
@roles_required("admin", "doctor")
def abonar_pago(pago_id):
    abono = float(request.form.get("abono") or 0)
    metodo_pago = request.form.get("metodo_pago") or "Efectivo"
    pg = query_one("SELECT * FROM pagos WHERE id = %s", (pago_id,))
    if not pg:
        return redirect(url_for("recetas_pagos"))

    nuevo_pagado = min(float(pg["monto"]), float(pg["monto_pagado"]) + max(0.0, abono))
    nuevo_estado = "Pagado" if nuevo_pagado >= float(pg["monto"]) else "Parcial"

    execute_sql(
        "UPDATE pagos SET monto_pagado = %s, metodo_pago = %s, estado = %s WHERE id = %s",
        (nuevo_pagado, metodo_pago, nuevo_estado, pago_id),
    )
    flash("Abono aplicado correctamente.", "success")
    return redirect(url_for("recetas_pagos"))


@app.route("/pagos/eliminar/<int:pago_id>", methods=["POST"])
@roles_required("admin")
def eliminar_pago(pago_id):
    execute_sql("DELETE FROM pagos WHERE id = %s", (pago_id,))
    flash("Movimiento eliminado de caja.", "success")
    return redirect(url_for("recetas_pagos"))




@app.route("/perfil", methods=["GET", "POST"])
@login_required
def perfil():
    user = current_user()
    medico = get_medico_by_user(user["id"]) if user["rol"] == "doctor" else None
    paciente = get_paciente_by_user(user["id"]) if user["rol"] == "paciente" else None
    sillones = query_all("SELECT * FROM sillones ORDER BY id ASC")

    if request.method == "POST":
        nombre = (request.form.get("nombre") or user["nombre"]).strip()
        apellidos = (request.form.get("apellidos") or user["apellidos"]).strip()
        email = (request.form.get("email") or user["email"]).strip().lower()
        telefono = (request.form.get("telefono") or user["telefono"]).strip()
        cedula = (request.form.get("cedula") or user["cedula_profesional"]).strip()

        execute_sql(
            "UPDATE usuarios SET nombre=%s, apellidos=%s, email=%s, telefono=%s, cedula_profesional=%s WHERE id=%s",
            (nombre, apellidos, email, telefono, cedula, user["id"]),
        )

        if medico:
            especialidad = (request.form.get("especialidad") or medico["especialidad"]).strip()
            turno = (request.form.get("turno") or medico["turno"]).strip()
            dias = (request.form.get("dias_atencion") or medico["dias_atencion"]).strip()
            observaciones = (request.form.get("observaciones") or "").strip()
            sillon_id = request.form.get("sillon_id") or medico["sillon_id"]
            execute_sql(
                "UPDATE medicos SET nombre=%s, apellidos=%s, cedula=%s, email=%s, telefono=%s, "
                "especialidad=%s, turno=%s, dias_atencion=%s, observaciones=%s, sillon_id=%s WHERE id=%s",
                (nombre, apellidos, cedula, email, telefono, especialidad, turno, dias, observaciones, sillon_id or None, medico["id"]),
            )

        if paciente:
            alergias = (request.form.get("alergias") or paciente["alergias"]).strip()
            edad = int(request.form.get("edad") or paciente["edad"])
            execute_sql(
                "UPDATE pacientes SET nombre=%s, apellidos=%s, email=%s, telefono=%s, alergias=%s, edad=%s WHERE id=%s",
                (nombre, apellidos, email, telefono, alergias, edad, paciente["id"]),
            )

        flash("Cambios guardados en tu perfil clínico.", "success")
        return redirect(url_for("perfil"))

    return render_template(
        "Perfil.html",
        user=user,
        today=datetime.date.today().isoformat(),
        medico=medico,
        paciente=paciente,
        sillones=sillones,
    )


@app.route("/perfil/password", methods=["POST"])
@login_required
def cambiar_password():
    user_id = session["user_id"]
    current_pw = request.form.get("current_password") or ""
    new_pw = request.form.get("new_password") or ""

    row = query_one("SELECT password_hash FROM usuarios WHERE id = %s", (user_id,))
    if not row or not check_password_hash(row["password_hash"], current_pw):
        flash("La contraseña actual no es correcta.", "error")
        return redirect(url_for("perfil"))

    if len(new_pw) < 8:
        flash("La nueva contraseña debe tener al menos 8 caracteres.", "error")
        return redirect(url_for("perfil"))

    execute_sql("UPDATE usuarios SET password_hash = %s WHERE id = %s", (generate_password_hash(new_pw), user_id))
    flash("Contraseña actualizada correctamente.", "success")
    return redirect(url_for("perfil"))


if __name__ == "__main__":
    app.run(debug=True, host="127.0.0.1", port=5000)
