# Documentacion de API - PRIMED Backend

Esta documentacion resume los endpoints disponibles en el backend de PRIMED (`FastAPI`) y su uso esperado para frontend e integraciones.

## 1) Informacion general

- Framework: `FastAPI`
- Formato de datos: `application/json` (excepto cargas de archivo)
- Base URL local: `http://localhost:8000`
- Base URL produccion (referencia): `https://primedia.cl/api`
- Documentacion automatica:
  - Swagger UI: `/docs`
  - ReDoc: `/redoc`
  - OpenAPI JSON: `/openapi.json`

## 2) Autenticacion y sesion

La API utiliza JWT en cookie `HttpOnly` (`access_token`).

- El login crea cookie de sesion (`POST /auth/login`).
- El logout elimina cookie (`POST /auth/logout`).
- La sesion actual se valida con cookie (`GET /auth/session`).

Notas importantes:

- Los endpoints protegidos esperan cookie, no header `Authorization: Bearer ...` en el flujo principal actual.
- Si falta cookie o el token expiro, la API responde `401`.

## 3) Roles

Roles definidos (`app/schemas/auth.py`):

- `directivo` = 0
- `admin` = 1
- `apoyo_directivo` = 2
- `enfermero_a` = 3
- `jefe_otorrinolaringologia` = 4
- `medico` = 5

Algunos endpoints restringen acceso por rol usando `require_role(...)`.

## 4) Convenciones

- Cuerpo JSON para `POST`/`PUT`/`PATCH` salvo cargas `multipart/form-data`.
- Respuestas de exito comunes: `200`, `201`, `204`.
- Errores comunes: `400`, `401`, `403`, `404`, `409`, `500`.

---

## 5) Endpoints

### 5.1 Auth (`/auth`)

- `POST /auth/login`
  - Body:
    - `rut: string`
    - `password: string`
  - Respuesta: `{ "message": "Inicio de sesion exitoso" }` y set-cookie `access_token`.

- `POST /auth/logout`
  - Respuesta: `{ "message": "Sesion cerrada" }` y elimina cookie.

- `GET /auth/session`
  - Requiere sesion activa.
  - Respuesta: `{ id, user, rol }`.

### 5.2 Usuarios (`/usuarios`)

- `GET /usuarios/`
  - Lista usuarios.
  - Requiere `admin`.

- `GET /usuarios/me`
  - Perfil del usuario autenticado.

- `GET /usuarios/me/info`
  - Resumen: `nombre`, `rut`, `email`, `telefono`.

- `PATCH /usuarios/me/password`
  - Body: `{ actual, nueva }`.
  - Cambia password del propio usuario.

- `PATCH /usuarios/me`
  - Body opcional: `{ rut?, nombre?, email?, telefono? }`.
  - Actualiza perfil propio.

- `PUT /usuarios/rol/{id}/{rol}`
  - Cambia rol por id.
  - Requiere `admin` o `jefe_otorrinolaringologia`.

- `GET /usuarios/medicos`
  - Lista medicos para selects/labels.

- `POST /usuarios/create`
  - Body: `UsuarioCreate` (`nombre`, `rut`, `telefono`, `email`, `rol`).
  - Crea usuario (segun permisos del servicio).

- `PUT /usuarios/{rut}/reset-password`
  - Genera password temporal y la envia por correo.

- `PATCH /usuarios/state/{id}`
  - Activa/desactiva usuario.
  - Requiere `admin` o `jefe_otorrinolaringologia`.

- `GET /usuarios/all?page=1&limite=20`
  - Lista paginada.
  - Requiere `admin` o `jefe_otorrinolaringologia`.

### 5.3 Paciente (`/paciente`)

- `GET /paciente/general/{id}`
  - Datos generales de paciente.

- `GET /paciente/label`
  - Labels de pacientes.
  - Si el usuario es medico, filtra por sus asignaciones.

- `GET /paciente/top`
  - Top de pacientes segun criterio del servicio.

- `POST /paciente/`
  - Body: `PacientCreate`.
  - Crea paciente.

- `PUT /paciente/{id}`
  - Body: `PacientCreate`.
  - Actualiza paciente.

- `GET /paciente/admision/{id}`
  - Obtiene fecha de admision.

- `PUT /paciente/admision/{id}`
  - Body: `{ admision_date }`.
  - Actualiza fecha de admision.

- `PUT /paciente/{id}/medico`
  - Body: `{ medico_id }`.
  - Requiere `admin` o `jefe_otorrinolaringologia`.
  - Respuesta: `204 No Content`.

- `GET /paciente/historial/{id}`
  - Historial del paciente.

- `GET /paciente/{paciente_id}/periodos`
  - Lista todos los periodos (activos/inactivos).

- `GET /paciente/{paciente_id}/patologias-historicas`
  - Patologias unicas historicas del paciente.

- `GET /paciente/{paciente_id}/periodos/activos`
  - Lista periodos activos del paciente.

- `POST /paciente/{paciente_id}/periodo`
  - Body: `PeriodoEsperaCreate`.
  - Crea nuevo periodo de espera.

- `PUT /paciente/periodo/{periodo_id}/cerrar`
  - Body: `PeriodoEsperaCerrar` (`causal`, `detalle?`, `fecha_fin_espera?`).
  - Cierra periodo.

- `GET /paciente/periodo/{periodo_id}/informacion-medica`
  - Informacion medica asociada al periodo.

- `GET /paciente/periodo/{periodo_id}/informacion-psicosocial`
  - Informacion psicosocial asociada al periodo.

- `PUT /paciente/periodo/{periodo_id}/informacion-medica`
  - Body: `dict` (estructura esperada por servicio).
  - Actualiza info medica de periodo.

- `PUT /paciente/{paciente_id}/informacion-psicosocial`
  - Body: `dict`.
  - Actualiza info psicosocial del paciente.

### 5.4 Patologia (`/patologia`)

- `GET /patologia/`
  - Lista patologias.

- `POST /patologia/`
  - Body: `{ nombre }`.
  - Crea patologia.

### 5.5 Medical (`/medical`)

- `GET /medical/paciente/{paciente_id}`
  - Info medica por paciente.

- `POST /medical/create/{paciente_id}`
  - Body: `InformacionMedicaCreate`.
  - Crea registro medico.

- `PUT /medical/update/{id}`
  - Body: `InformacionMedicaCreate`.
  - Actualiza registro medico.

`InformacionMedicaCreate`:

- `cirugia_larga: bool`
- `cama_cuidado_critico: bool`
- `trastorno_sueno: int`
- `dolor_eva: int`
- `otras_limitaciones: int`
- `hallazgos_anormales: int`
- `progresion_severidad: int`
- `mejora_cirugia: int`
- `desarrollo_comorbilidades: int`
- `urgencia_relativa: int`
- `insumo_especial: string`
- `equipo_especial: string`
- `plazo_maximo_cirugia: datetime`

### 5.6 Psicosocial (`/psicosocial`)

- `POST /psicosocial/create/{paciente_id}`
  - Body: `InformacionPsicosocialCreate`.

- `PUT /psicosocial/update/{id}`
  - Body: `InformacionPsicosocialCreate`.

- `GET /psicosocial/paciente/{paciente_id}`
  - Obtiene info psicosocial del paciente.

`InformacionPsicosocialCreate`:

- `dificultad_traslado: int`
- `disminucion_actividad_domestica: int`
- `disminucion_habilidad_estudiar: int`
- `disminucion_habilidad_trabajar: int`
- `necesita_cuidador: int`
- `residencia: int`
- `responsable_cuidado: int`

### 5.7 Diagnostico (`/diagnostico`)

- `GET /diagnostico`
  - Lista diagnosticos.

- `GET /diagnostico/paciente/{paciente_id}`
  - Diagnosticos por paciente.

- `GET /diagnostico/periodo/{periodo_id}`
  - Diagnosticos por periodo.

- `GET /diagnostico/detalle/paciente/{paciente_id}`
  - Diagnosticos detallados por paciente.

- `GET /diagnostico/detalle/periodo/{periodo_id}`
  - Diagnosticos detallados por periodo.

- `PUT /diagnostico/paciente/{paciente_id}`
  - Body: `UpdateDiagnosticoRequest` (`diagnosticos: int[]`, `detalle: string`).

- `PUT /diagnostico/periodo/{periodo_id}`
  - Body: `UpdateDiagnosticoRequest`.

- `POST /diagnostico/create`
  - Body: `{ nombre: string, peso: int }`.

### 5.8 Priority (`/priority`)

- `POST /priority/static/calculator/{periodo_id}`
  - Calcula puntaje estatico de priorizacion para un periodo.
  - Puede devolver `400` si faltan datos clinicos/psicosociales/diagnosticos.

- `POST /priority/list/refresh`
  - Recalcula/actualiza lista priorizada.

- `POST /priority/predict/refresh`
  - Refresca predicciones usando modelo ML cargado en `app.state`.

- `GET /priority/explain/{periodo_id}`
  - Devuelve explicacion SHAP (`ShapExplanationResponse`).

- `GET /priority/simulate/{periodo_id}/{months}`
  - Simulacion de evolucion de score.

- `GET /priority/simulate/worst/{periodo_id}/{months}`
  - Simulacion peor escenario.

- `GET /priority/periodos-diagnosticos/{paciente_id}`
  - Periodos activos con diagnosticos y posiciones.

- `GET /priority/list?page=1&limit=10&...`
  - Lista priorizada paginada.
  - Filtros opcionales:
    - `fecha_ingreso_min`
    - `fecha_ingreso_max`
    - `plazo_maximo_cirugia_min`
    - `plazo_maximo_cirugia_max`
    - `search`

- `GET /priority/list/export`
  - Exporta lista priorizada en CSV.

- `GET /priority/detail/{id}`
  - Detalle de periodo (diagnosticos, patologias, equipo, insumo, detalle).

- `GET /priority/list/selected?page=1&limit=10&search=`
  - Lista paginada de pacientes seleccionados.

- `GET /priority/list/eliminated?page=1&limit=10&search=`
  - Lista paginada de pacientes eliminados/salidos.

### 5.9 Surgery (`/surgery`)

- `POST /surgery/delete`
  - Body: `CausalAsignar`.
  - Elimina/asocia causal de suspension segun logica interna.

- `POST /surgery/create/{periodo_id}/{fecha}`
  - Agenda cirugia para periodo.

- `PUT /surgery/reprogramar/{periodo_id}/{fecha}`
  - Reprograma cirugia.

### 5.10 Causales (`/causales`)

- `GET /causales/index`
  - Lista causales.

- `GET /causales/labels`
  - Lista para labels/select (`id`, `numero`, `nombre`).

- `PUT /causales/update/{id}`
  - Body: `CausalCreate` (`numero`, `nombre`, `definicion`).
  - Actualiza causal.

- `DELETE /causales/delete/{id}`
  - Elimina causal.
  - Respuesta: `204 No Content`.

- `POST /causales/create`
  - Body: `CausalCreate`.
  - Crea causal.

### 5.11 Report (`/report`)

Todos requieren sesion activa.

- `GET /report/tiempo-espera?medico=`
- `GET /report/tiempo-espera/{periodo_id}`
- `GET /report/pacientes-superan-tmax`
- `GET /report/vulnerabilidad?mes=&anio=&medico=`
- `GET /report/vulnerabilidad/{periodo_id}?mes=&anio=`
- `GET /report/puntuacion?medico=`
- `GET /report/puntuacion/{periodo_id}`
- `GET /report/superan-tmax?medico=`
- `GET /report/espera/diagnostico?medico=`
- `GET /report/cirugias/primed?mes=&anio=&medico=`
- `GET /report/reduccion-sobre-tmax?anio=&medico=`
- `GET /report/cirugias-suspendidas?mes=&anio=&medico=`

### 5.12 Data (`/data`)

- `POST /data/load-pacientes`
  - Tipo: `multipart/form-data`
  - Campo: `file` (`UploadFile`)
  - Procesa archivo Excel para carga masiva.
  - Respuesta: `{ "status": "Archivo procesado, revisa la consola" }`.

---

## 6) Ejemplos de uso

### Login

```bash
curl -X POST "http://localhost:8000/auth/login" \
  -H "Content-Type: application/json" \
  -d '{"rut":"11111111-1","password":"mi_password"}' \
  -c cookies.txt
```

### Consultar sesion usando cookie

```bash
curl -X GET "http://localhost:8000/auth/session" \
  -b cookies.txt
```

### Crear paciente

```bash
curl -X POST "http://localhost:8000/paciente/" \
  -H "Content-Type: application/json" \
  -b cookies.txt \
  -d '{
    "edad": 45,
    "fichaClinica": 12345,
    "nombre": "Paciente Demo",
    "rut": "12345678-9",
    "genero": "M",
    "telefono": "+56912345678",
    "patologias": [1,2]
  }'
```

### Calcular puntaje estatico

```bash
curl -X POST "http://localhost:8000/priority/static/calculator/10" \
  -b cookies.txt
```

### Exportar lista priorizada CSV

```bash
curl -X GET "http://localhost:8000/priority/list/export" \
  -b cookies.txt \
  -o priority_list.csv
```

---

## 7) Recomendaciones para integracion

- Usar cliente HTTP con soporte de cookies persistentes.
- En frontend, habilitar `withCredentials: true` en peticiones cross-origin.
- Manejar `401` redirigiendo a login y limpiando estado local.
- Para endpoints de priorizacion, validar previamente que el periodo tenga:
  - Informacion medica
  - Informacion psicosocial
  - Diagnosticos

## 8) Fuente de verdad tecnica

Esta guia es una referencia operativa. La fuente de verdad para contratos en tiempo real es el esquema OpenAPI generado por FastAPI en `/openapi.json`.
