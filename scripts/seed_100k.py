#!/usr/bin/env python3
"""
Carga masiva reproducible (>= 100 000 registros por tabla de dominio) mediante PostgreSQL COPY.
Respeta las 3 tablas de catálogo fijo (core.roles, core.categorias_producto, ops.tipos_gasto)
y garantiza coherencia referencial y de reglas de negocio (RN-01 a RN-14).
"""

import argparse
import io
import os
import random
import time
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

import psycopg2
from argon2 import PasswordHasher

BATCH_SIZE = 20_000
BASE_DATE = date(2024, 1, 1)
BASE_DT = datetime(2024, 1, 1, 10, 0, tzinfo=timezone.utc)

CIUDADES = (
    "Santa Cruz",
    "La Paz",
    "Cochabamba",
    "Sucre",
    "Tarija",
    "Oruro",
)

PREFIJOS_DISENO = (
    "Gato",
    "Zorro",
    "Dragon",
    "Ajolote",
    "Capybara",
    "Polilla",
    "Luna",
    "Rana",
    "Lobo",
    "Cuervo",
    "Koi",
    "Buhito",
    "Fenix",
    "Mishi",
    "Oso",
)

ESTILOS_DISENO = (
    "Samurai",
    "Espacial",
    "Holografico",
    "Acuarela",
    "Cyber",
    "Chibi",
    "Botanico",
    "Retro",
    "Nocturno",
    "Andino",
    "Pixel",
    "Gotico",
    "Pastel",
    "Solar",
    "Minimal",
)

DESCRIPCIONES_GASTO = (
    "Pago de espacio y mesa",
    "Impresion externa de laminas",
    "Lote de pines metalicos y llaveros",
    "Papel vinil adhesivo y laminado",
    "Servicio de troquelado de stickers",
    "Bolsas kraft y celofan para stand",
    "Taxi ida y vuelta con materiales",
    "Almuerzo y agua del equipo en feria",
)

DEMO_USERS = [
    (1, "admin@negocio.bo", "Admin Principal", "ADMIN"),
    (2, "leonardo@negocio.bo", "Leonardo Mallea", "PRODUCTOR"),
    (3, "camille@negocio.bo", "Camille Mallea", "CAJERA"),
    (4, "andres@negocio.bo", "Andres Mallea", "GESTOR_INVENTARIO"),
    (5, "cliente@negocio.bo", "Cliente Demo", "CLIENTE"),
]


def get_connection():
    return psycopg2.connect(
        host=os.getenv("POSTGRES_HOST", "db"),
        port=int(os.getenv("POSTGRES_PORT", "5432")),
        dbname=os.getenv("POSTGRES_DB", "stickers_ferias"),
        user=os.getenv("POSTGRES_USER", "stickers_app"),
        password=os.getenv("POSTGRES_PASSWORD", "cambia_esta_clave_en_local"),
    )


def copy_rows(cur, table: str, columns: tuple[str, ...], row_iter) -> int:
    cols_sql = ", ".join(columns)
    sql = f"COPY {table} ({cols_sql}) FROM STDIN WITH (FORMAT text, NULL '\\N')"
    buf = io.StringIO()
    count = 0
    in_buf = 0

    for row in row_iter:
        buf.write("\t".join(row) + "\n")
        count += 1
        in_buf += 1
        if in_buf >= BATCH_SIZE:
            buf.seek(0)
            cur.copy_expert(sql, buf)
            buf = io.StringIO()
            in_buf = 0

    if in_buf > 0:
        buf.seek(0)
        cur.copy_expert(sql, buf)
    return count


def money_str(cents: int) -> str:
    sign = "-" if cents < 0 else ""
    abs_c = abs(cents)
    return f"{sign}{abs_c // 100}.{abs_c % 100:02d}"


def load_catalogs(cur):
    cur.execute("SELECT codigo, id FROM core.roles")
    roles = dict(cur.fetchall())
    if len(roles) < 5:
        raise RuntimeError("Faltan roles iniciales en core.roles. Ejecuta las migraciones de Django primero.")

    cur.execute("SELECT codigo, id, precio_unitario, plazo_proveedor_dias FROM core.categorias_producto")
    categorias = {}
    for codigo, cid, precio, plazo in cur.fetchall():
        categorias[codigo] = {
            "id": cid,
            "codigo": codigo,
            "precio_cents": int((Decimal(str(precio)) * 100).quantize(Decimal("1"))),
            "plazo": int(plazo),
        }
    if len(categorias) < 7:
        raise RuntimeError("Faltan categorías iniciales en core.categorias_producto.")

    cur.execute("SELECT id, codigo FROM ops.tipos_gasto ORDER BY id")
    tipos_gasto = cur.fetchall()
    if len(tipos_gasto) < 8:
        raise RuntimeError("Faltan los 8 rubros en ops.tipos_gasto. Ejecuta las migraciones de Flask primero.")

    return roles, categorias, tipos_gasto


def truncate_domain_tables(cur):
    cur.execute(
        """
        TRUNCATE TABLE
            ops.venta_items,
            ops.ventas,
            ops.gastos_feria,
            ops.liquidaciones_feria,
            ops.cierres_caja,
            ops.reservas,
            ops.ferias,
            core.encargos,
            core.mermas,
            core.conteos_feria,
            core.lotes_impresion,
            core.pedidos_proveedor,
            core.consentimientos_diseno,
            core.disenos,
            core.identidades_oauth,
            core.usuarios
        RESTART IDENTITY CASCADE;
        """
    )


def reset_sequences(cur):
    tables = [
        "core.usuarios",
        "core.identidades_oauth",
        "core.disenos",
        "core.consentimientos_diseno",
        "core.pedidos_proveedor",
        "core.lotes_impresion",
        "core.conteos_feria",
        "core.mermas",
        "core.encargos",
        "ops.ferias",
        "ops.gastos_feria",
        "ops.ventas",
        "ops.venta_items",
        "ops.liquidaciones_feria",
        "ops.cierres_caja",
        "ops.reservas",
    ]
    for tbl in tables:
        cur.execute(
            f"SELECT setval(pg_get_serial_sequence('{tbl}', 'id'), "
            f"COALESCE((SELECT MAX(id) FROM {tbl}), 1), true);"
        )


def run_seed(n: int, seed_value: int, do_truncate: bool) -> None:
    t0 = time.perf_counter()
    rng = random.Random(seed_value)
    demo_hash = PasswordHasher().hash("Password123!")

    conn = get_connection()
    conn.autocommit = False

    try:
        with conn.cursor() as cur:
            roles, categorias, tipos_gasto = load_catalogs(cur)
            if do_truncate:
                print("[1/18] Limpiando tablas de dominio (conservando catálogos fijos)...")
                truncate_domain_tables(cur)

            # Distribución de IDs de usuarios por rol (para FKs 100% coherentes sin lookups)
            # 1..5: cuentas demo (ADMIN, PRODUCTOR, CAJERA, GESTOR_INVENTARIO, CLIENTE)
            # 6..505: PRODUCTOR | 506..1005: CAJERA | 1006..1505: GESTOR_INVENTARIO | 1506..1515: ADMIN | 1516..n: CLIENTE
            prod_ids = [2] + list(range(6, 506))
            caj_ids = [3] + list(range(506, 1006))
            gest_ids = [4] + list(range(1006, 1506))
            admin_ids = [1] + list(range(1506, 1516))
            cliente_min_id = 1516
            cliente_max_id = n

            def gen_usuarios():
                for uid, email, nombre, rol_cod in DEMO_USERS:
                    yield (
                        str(uid),
                        email,
                        nombre,
                        demo_hash,
                        "1",
                        "t",
                        BASE_DT.isoformat(),
                        str(roles[rol_cod]),
                    )
                for uid in range(6, n + 1):
                    if uid <= 505:
                        rol_cod = "PRODUCTOR"
                        nombre = f"Productor {uid}"
                    elif uid <= 1005:
                        rol_cod = "CAJERA"
                        nombre = f"Cajera {uid}"
                    elif uid <= 1505:
                        rol_cod = "GESTOR_INVENTARIO"
                        nombre = f"Gestor {uid}"
                    elif uid <= 1515:
                        rol_cod = "ADMIN"
                        nombre = f"Admin {uid}"
                    else:
                        rol_cod = "CLIENTE"
                        nombre = f"Cliente {uid}"
                    activo = "f" if (uid > 2000 and uid % 50 == 0) else "t"
                    creado = (BASE_DT + timedelta(minutes=uid * 5)).isoformat()
                    pwd = demo_hash if uid <= 2000 else "\\N"
                    yield (
                        str(uid),
                        f"u{uid:06d}@stickers.bo",
                        nombre,
                        pwd,
                        "1",
                        activo,
                        creado,
                        str(roles[rol_cod]),
                    )

            c = copy_rows(
                cur,
                "core.usuarios",
                ("id", "email", "nombre", "password_hash", "token_version", "activo", "creado_en", "rol_id"),
                gen_usuarios(),
            )
            print(f"[2/18] core.usuarios: {c:,} filas")

            def gen_oauth():
                for i in range(1, n + 1):
                    prov = "GITHUB" if i % 2 == 0 else "GOOGLE"
                    prefix = "gh" if prov == "GITHUB" else "gg"
                    creado = (BASE_DT + timedelta(minutes=i * 5 + 1)).isoformat()
                    yield (str(i), prov, f"{prefix}-seed-{i:06d}", creado, str(i))

            c = copy_rows(
                cur,
                "core.identidades_oauth",
                ("id", "proveedor", "proveedor_uid", "creado_en", "usuario_id"),
                gen_oauth(),
            )
            print(f"[3/18] core.identidades_oauth: {c:,} filas")

            # Metadatos compactos de diseños para coherencia en consentimientos, lotes y mermas
            cat_list = list(categorias.values())
            diseno_autor = [0] * (n + 1)
            diseno_cat_idx = [0] * (n + 1)
            diseno_es_fav = bytearray(n + 1)
            creadores_ids = prod_ids + gest_ids

            def gen_disenos():
                for did in range(1, n + 1):
                    autor_id = creadores_ids[did % len(creadores_ids)]
                    cat_idx = rng.randrange(len(cat_list))
                    cat = cat_list[cat_idx]
                    es_fav = (did % 4 == 0)
                    tipo_demanda = "FAVORITO" if es_fav else "REGULAR"
                    es_clave = es_fav and (did % 8 == 0)
                    stock_min = 15 if es_clave else (10 if es_fav else 6)

                    # ~15% bajo mínimo para alimentar alertas y Vista Admin 1
                    if did % 7 == 0:
                        stock_actual = rng.randint(0, stock_min - 1)
                    else:
                        stock_actual = rng.randint(stock_min, stock_min + 45)
                    stock_reservado = rng.randint(0, min(3, stock_actual)) if did % 10 == 0 else 0
                    activo = "f" if did % 33 == 0 else "t"

                    diseno_autor[did] = autor_id
                    diseno_cat_idx[did] = cat_idx
                    diseno_es_fav[did] = 1 if es_fav else 0

                    titulo = (
                        f"{PREFIJOS_DISENO[did % len(PREFIJOS_DISENO)]} "
                        f"{ESTILOS_DISENO[(did // len(PREFIJOS_DISENO)) % len(ESTILOS_DISENO)]} #{did:06d}"
                    )
                    creado = (BASE_DT + timedelta(minutes=did * 4)).isoformat()
                    yield (
                        str(did),
                        titulo,
                        tipo_demanda,
                        str(stock_actual),
                        str(stock_reservado),
                        str(stock_min),
                        "t" if es_clave else "f",
                        activo,
                        creado,
                        str(autor_id),
                        str(cat["id"]),
                    )

            c = copy_rows(
                cur,
                "core.disenos",
                (
                    "id",
                    "titulo",
                    "tipo_demanda",
                    "stock_actual",
                    "stock_reservado",
                    "stock_minimo",
                    "es_pieza_clave",
                    "activo",
                    "creado_en",
                    "autor_id",
                    "categoria_id",
                ),
                gen_disenos(),
            )
            print(f"[4/18] core.disenos: {c:,} filas")

            def gen_consentimientos():
                for i in range(1, n + 1):
                    autor_id = diseno_autor[i]
                    beneficiario_id = creadores_ids[(i + 1) % len(creadores_ids)]
                    if beneficiario_id == autor_id:
                        beneficiario_id = creadores_ids[(i + 2) % len(creadores_ids)]
                    otorgado = BASE_DT + timedelta(minutes=i * 4 + 30)
                    activo = i % 3 != 0
                    revocado = "\\N" if activo else (otorgado + timedelta(days=15)).isoformat()
                    yield (
                        str(i),
                        "t" if activo else "f",
                        otorgado.isoformat(),
                        revocado,
                        str(beneficiario_id),
                        str(autor_id),
                        str(i),
                    )

            c = copy_rows(
                cur,
                "core.consentimientos_diseno",
                ("id", "activo", "otorgado_en", "revocado_en", "beneficiario_id", "otorgado_por_id", "diseno_id"),
                gen_consentimientos(),
            )
            print(f"[5/18] core.consentimientos_diseno: {c:,} filas")

            # Ferias: n liquidadas (1..n) + 200 operativas en estados vivos (n+1 .. n+200)
            total_ferias = n + 200
            feria_inicio_offset = [0] * (total_ferias + 1)

            def gen_ferias():
                estados_extra = ("POSTULADA", "CONFIRMADA", "EN_CURSO", "VENTAS_CERRADAS")
                for fid in range(1, total_ferias + 1):
                    if fid <= n:
                        estado = "LIQUIDADA"
                        offset_dias = (fid * 3) % 900
                    else:
                        estado = estados_extra[(fid - n - 1) % 4]
                        offset_dias = 1050 + (fid - n)
                    feria_inicio_offset[fid] = offset_dias
                    f_ini = BASE_DATE + timedelta(days=offset_dias)
                    f_fin = f_ini + timedelta(days=1)
                    cierre = datetime(f_ini.year, f_ini.month, f_ini.day, 22, 0, tzinfo=timezone.utc)
                    creado = datetime(f_ini.year, f_ini.month, f_ini.day, 8, 0, tzinfo=timezone.utc) - timedelta(days=40)
                    ciudad = CIUDADES[fid % len(CIUDADES)]
                    nombre = f"Feria Arte {ciudad} #{fid:06d}"
                    yield (
                        str(fid),
                        nombre,
                        ciudad,
                        f_ini.isoformat(),
                        f_fin.isoformat(),
                        cierre.isoformat(),
                        estado,
                        creado.isoformat(),
                    )

            c = copy_rows(
                cur,
                "ops.ferias",
                ("id", "nombre", "ciudad", "fecha_inicio", "fecha_fin", "cierre_dia_1", "estado", "creado_en"),
                gen_ferias(),
            )
            print(f"[6/18] ops.ferias: {c:,} filas (100 000 LIQUIDADA + 200 activas)")

            cats_proveedor = (categorias["PIN"], categorias["LLAVERO"], categorias["ARTE_GRANDE"])
            estados_pedido = ("SOLICITADO", "RECIBIDO", "CANCELADO")

            def gen_pedidos_proveedor():
                for i in range(1, n + 1):
                    fid = i
                    cat = cats_proveedor[i % 3]
                    f_ini = BASE_DATE + timedelta(days=feria_inicio_offset[fid])
                    # RN-02: cumple estrictamente el plazo mínimo previo a fecha_inicio
                    anticipacion = cat["plazo"] + (i % 15)
                    f_ped = f_ini - timedelta(days=anticipacion)
                    creado = datetime(f_ped.year, f_ped.month, f_ped.day, 12, 0, tzinfo=timezone.utc)
                    prod_id = prod_ids[i % len(prod_ids)]
                    estado = "RECIBIDO" if i % 10 != 0 else estados_pedido[i % 3]
                    yield (
                        str(i),
                        str(fid),
                        str(rng.randint(15, 120)),
                        f_ped.isoformat(),
                        estado,
                        creado.isoformat(),
                        str(cat["id"]),
                        str(prod_id),
                    )

            c = copy_rows(
                cur,
                "core.pedidos_proveedor",
                ("id", "feria_id", "cantidad", "fecha_pedido", "estado", "creado_en", "categoria_id", "productor_id"),
                gen_pedidos_proveedor(),
            )
            print(f"[7/18] core.pedidos_proveedor: {c:,} filas")

            def gen_lotes():
                for i in range(1, n + 1):
                    # RN-07: REGULAR <= 9, FAVORITO <= 30
                    cantidad = rng.randint(1, 30) if diseno_es_fav[i] else rng.randint(1, 9)
                    f_lote = BASE_DATE + timedelta(days=i % 900)
                    creado = datetime(f_lote.year, f_lote.month, f_lote.day, 15, 0, tzinfo=timezone.utc)
                    prod_id = prod_ids[i % len(prod_ids)]
                    yield (str(i), str(cantidad), f_lote.isoformat(), creado.isoformat(), str(i), str(prod_id))

            c = copy_rows(
                cur,
                "core.lotes_impresion",
                ("id", "cantidad", "fecha_lote", "creado_en", "diseno_id", "productor_id"),
                gen_lotes(),
            )
            print(f"[8/18] core.lotes_impresion: {c:,} filas")

            def gen_conteos():
                for i in range(1, n + 1):
                    fid = i  # Garantiza unicidad (feria_id, diseno_id)
                    # Concentra 40% de conteos en diseños top (1..2000) para ranking realista en Vista Admin 1
                    did = (i % 2000) + 1 if i % 5 < 2 else i
                    inicial = rng.randint(10, 40)
                    reimp = rng.randint(0, 10) if i % 4 == 0 else 0
                    # RN-13: cantidad_final <= cantidad_inicial + reimpresiones_intermedias
                    final = rng.randint(0, inicial + reimp)
                    f_ini = BASE_DATE + timedelta(days=feria_inicio_offset[fid])
                    reg = datetime(f_ini.year, f_ini.month, f_ini.day, 23, 0, tzinfo=timezone.utc)
                    gest_id = gest_ids[i % len(gest_ids)]
                    yield (
                        str(i),
                        str(fid),
                        str(inicial),
                        str(reimp),
                        str(final),
                        reg.isoformat(),
                        str(did),
                        str(gest_id),
                    )

            c = copy_rows(
                cur,
                "core.conteos_feria",
                (
                    "id",
                    "feria_id",
                    "cantidad_inicial",
                    "reimpresiones_intermedias",
                    "cantidad_final",
                    "registrado_en",
                    "diseno_id",
                    "gestor_id",
                ),
                gen_conteos(),
            )
            print(f"[9/18] core.conteos_feria: {c:,} filas")

            def gen_mermas():
                for i in range(1, n + 1):
                    did = (i % 5000) + 1 if i % 3 == 0 else i
                    cat = cat_list[diseno_cat_idx[did]]
                    cod = cat["codigo"]
                    cantidad = rng.randint(1, 5)
                    # RN-11: resolución coherente por categoría
                    if cod in ("STICKER_REGULAR", "STICKER_CHIQUITO"):
                        if i % 2 == 0:
                            tipo_res, desc_pct, precio_liq = "PRECIO_BS1", "\\N", "1.00"
                        else:
                            tipo_res, desc_pct, precio_liq = "BAJA_VENDIDO", "\\N", "0.00"
                    elif cod in ("PIN", "LLAVERO"):
                        if i % 3 != 0:
                            pct = rng.choice((20, 30, 50, 70, 80))
                            tipo_res = "DESCUENTO"
                            desc_pct = f"{pct}.00"
                            liq_cents = (cat["precio_cents"] * (100 - pct)) // 100
                            precio_liq = money_str(liq_cents)
                        else:
                            tipo_res, desc_pct, precio_liq = "PERDIDA", "\\N", "0.00"
                    elif cod == "ARTE_GRANDE":
                        tipo_res, desc_pct, precio_liq = "PERDIDA", "\\N", "0.00"
                    else:
                        tipo_res = "PERDIDA" if i % 2 == 0 else "BAJA_VENDIDO"
                        desc_pct, precio_liq = "\\N", "0.00"

                    reg = (BASE_DT + timedelta(minutes=i * 6)).isoformat()
                    gest_id = gest_ids[i % len(gest_ids)]
                    yield (
                        str(i),
                        str(cantidad),
                        tipo_res,
                        desc_pct,
                        precio_liq,
                        reg,
                        str(did),
                        str(gest_id),
                    )

            c = copy_rows(
                cur,
                "core.mermas",
                (
                    "id",
                    "cantidad",
                    "tipo_resolucion",
                    "descuento_porcentaje",
                    "precio_liquidacion",
                    "registrado_en",
                    "diseno_id",
                    "gestor_id",
                ),
                gen_mermas(),
            )
            print(f"[10/18] core.mermas: {c:,} filas")

            estados_encargo = ("PENDIENTE", "ACEPTADO", "RECHAZADO", "CANCELADO", "ENTREGADO")

            def gen_encargos():
                for i in range(1, n + 1):
                    estado = estados_encargo[i % 5]
                    cli_id = 5 if i <= 25 else rng.randint(cliente_min_id, cliente_max_id)
                    prod_id = "\\N" if estado == "PENDIENTE" else str(prod_ids[i % len(prod_ids)])
                    es_existente = (i % 3 == 0)
                    tipo_encargo = "EXISTENTE" if es_existente else "NUEVO"
                    diseno_res = str((i % n) + 1) if es_existente else "\\N"
                    cantidad = str(rng.randint(1, 5))
                    creado = (BASE_DT + timedelta(minutes=i * 5)).isoformat()
                    desc = f"Encargo personalizado tematico #{i:06d} con acabado laminado mate"
                    # RN-12: solo encargos APTO persisten en BD
                    yield (
                        str(i),
                        desc,
                        "APTO",
                        estado,
                        creado,
                        str(cli_id),
                        diseno_res,
                        prod_id,
                        tipo_encargo,
                        cantidad,
                    )

            c = copy_rows(
                cur,
                "core.encargos",
                (
                    "id",
                    "descripcion",
                    "etiqueta_contenido",
                    "estado",
                    "creado_en",
                    "cliente_id",
                    "diseno_reservado_id",
                    "productor_id",
                    "tipo_encargo",
                    "cantidad",
                ),
                gen_encargos(),
            )
            print(f"[11/18] core.encargos: {c:,} filas")

            # Acumuladores exactos en centavos para reconciliar gastos, ventas, cierres y liquidaciones
            gastos_feria_cents = [0] * (total_ferias + 1)
            ventas_feria_cents = [0] * (total_ferias + 1)

            def gen_gastos():
                for i in range(1, n + 1):
                    fid = i
                    tg_id, _tg_cod = tipos_gasto[i % len(tipos_gasto)]
                    monto_cents = rng.randint(400, 1500) * 100
                    gastos_feria_cents[fid] += monto_cents
                    f_ini = BASE_DATE + timedelta(days=feria_inicio_offset[fid])
                    reg = datetime(f_ini.year, f_ini.month, f_ini.day, 11, 0, tzinfo=timezone.utc)
                    caj_id = caj_ids[i % len(caj_ids)]
                    desc = f"{DESCRIPCIONES_GASTO[i % len(DESCRIPCIONES_GASTO)]} (Feria #{fid})"
                    yield (
                        str(i),
                        str(fid),
                        str(tg_id),
                        str(caj_id),
                        money_str(monto_cents),
                        desc,
                        reg.isoformat(),
                    )

            c = copy_rows(
                cur,
                "ops.gastos_feria",
                ("id", "feria_id", "tipo_gasto_id", "registrado_por_id", "monto", "descripcion", "registrado_en"),
                gen_gastos(),
            )
            print(f"[12/18] ops.gastos_feria: {c:,} filas")

            # Ventas (120 000): 100 000 activas en ferias liquidadas + 20 000 adicionales (incluyendo ANULADA/CAMBIADA)
            total_ventas_rows = n + 20_000
            venta_item_specs = []  # Se mantiene en streaming en 2 pasos usando semillas deterministas

            cat_arte = categorias["ARTE_GRANDE"]
            cat_reg = categorias["STICKER_REGULAR"]
            cat_paq10 = categorias["PAQUETE_10"]

            rng_ventas_seed = seed_value + 777

            def gen_ventas():
                rv = random.Random(rng_ventas_seed)
                for vid in range(1, total_ventas_rows + 1):
                    if vid <= n:
                        fid = vid
                        estado = "ACTIVA"
                        motivo = "\\N"
                        anulada_por = "\\N"
                        # Lote de venta para que la feria cubra los 3 tramos de RN-08 (<=1500, 1500..1800, >1800)
                        cantidad_arte = rv.randint(15, 75)
                        subtotal_cents = cantidad_arte * cat_arte["precio_cents"]
                        desc_cents = 0
                        total_cents = subtotal_cents
                    else:
                        extra_idx = vid - n
                        # Mezcla entre ferias liquidadas recientes y ferias EN_CURSO (n+3, n+7...)
                        fid = (n - 5000 + (extra_idx % 5000)) if extra_idx % 4 != 0 else (n + 3 + ((extra_idx % 50) * 4))
                        mod = extra_idx % 5
                        if mod in (0, 1):
                            estado = "ANULADA"
                            motivo = "ARREPENTIMIENTO" if extra_idx % 2 == 0 else "DANIO"
                            anulada_por = str(caj_ids[vid % len(caj_ids)])
                        elif mod == 2:
                            estado = "CAMBIADA"
                            motivo = "DANIO"
                            anulada_por = str(caj_ids[vid % len(caj_ids)])
                        else:
                            estado = "ACTIVA"
                            motivo = "\\N"
                            anulada_por = "\\N"

                        # Venta con promo 5xBs15 (7 stickers regulares = subtotal 35, desc 10, total 25)
                        subtotal_cents = 7 * cat_reg["precio_cents"]
                        desc_cents = 1000
                        total_cents = subtotal_cents - desc_cents

                    recibido_cents = total_cents + (rv.choice((0, 500, 1000, 2000)))
                    vuelto_cents = recibido_cents - total_cents
                    if estado in ("ACTIVA", "CAMBIADA"):
                        ventas_feria_cents[fid] += total_cents

                    caj_id = caj_ids[vid % len(caj_ids)]
                    if vid <= 40 or (vid > n and vid <= n + 40):
                        cli_id = "5"  # Comprobantes propios para Cliente Demo
                    elif vid % 4 == 0:
                        cli_id = "\\N"
                    else:
                        cli_id = str(rv.randint(cliente_min_id, cliente_max_id))

                    f_ini = BASE_DATE + timedelta(days=feria_inicio_offset[fid])
                    creado = datetime(f_ini.year, f_ini.month, f_ini.day, 14, vid % 60, tzinfo=timezone.utc)

                    yield (
                        str(vid),
                        f"SEED-F{fid}-{vid:06d}",
                        str(fid),
                        str(caj_id),
                        cli_id,
                        money_str(subtotal_cents),
                        money_str(desc_cents),
                        money_str(total_cents),
                        money_str(recibido_cents),
                        money_str(vuelto_cents),
                        estado,
                        motivo,
                        anulada_por,
                        creado.isoformat(),
                    )

            c = copy_rows(
                cur,
                "ops.ventas",
                (
                    "id",
                    "codigo_comprobante",
                    "feria_id",
                    "cajero_id",
                    "cliente_id",
                    "subtotal",
                    "descuento_promo",
                    "total",
                    "monto_recibido",
                    "vuelto",
                    "estado",
                    "motivo_anulacion",
                    "anulada_por_id",
                    "creado_en",
                ),
                gen_ventas(),
            )
            print(f"[13/18] ops.ventas: {c:,} filas")

            def gen_venta_items():
                # Replica exactamente la misma secuencia pseudoaleatoria que gen_ventas() sin guardar 120k tuplas en RAM
                rv = random.Random(rng_ventas_seed)
                item_id = 0
                for vid in range(1, total_ventas_rows + 1):
                    item_id += 1
                    if vid <= n:
                        cantidad = rv.randint(15, 75)
                        precio_c = cat_arte["precio_cents"]
                        sub_c = cantidad * precio_c
                        regalo_id = str((vid % n) + 1) if vid % 5 == 0 else "\\N"
                        cat_id = cat_arte["id"]
                    else:
                        cantidad = 7
                        precio_c = cat_reg["precio_cents"]
                        sub_c = cantidad * precio_c
                        regalo_id = "\\N"
                        cat_id = cat_reg["id"]
                    _ = rv.choice((0, 500, 1000, 2000))  # Sincroniza consumo RNG con monto_recibido
                    if not (vid <= 40 or (vid > n and vid <= n + 40)) and vid % 4 != 0:
                        _ = rv.randint(cliente_min_id, cliente_max_id)

                    yield (
                        str(item_id),
                        str(vid),
                        str(cat_id),
                        regalo_id,
                        str(cantidad),
                        money_str(precio_c),
                        money_str(sub_c),
                    )

            c = copy_rows(
                cur,
                "ops.venta_items",
                ("id", "venta_id", "categoria_id", "diseno_regalo_id", "cantidad", "precio_unitario", "subtotal_linea"),
                gen_venta_items(),
            )
            print(f"[14/18] ops.venta_items: {c:,} filas")

            def gen_liquidaciones():
                for fid in range(1, n + 1):
                    v_c = ventas_feria_cents[fid]
                    g_c = gastos_feria_cents[fid]
                    gan_c = v_c - g_c

                    # RN-08: 3 tramos exactos con bono de comida por hermano
                    if v_c > 180_000:
                        asig_c = 20_000
                        bono_c = 0
                    elif v_c > 150_000:
                        asig_c = 15_000
                        bono_c = 3_000 + ((fid % 6) * 1_000)  # Bs 30..80 por hermano
                    else:
                        asig_c = 15_000
                        bono_c = 0

                    fondo_c = gan_c - ((asig_c + bono_c) * 3)

                    # RN-09: total_ventas > total_gastos * 1.20
                    if g_c > 0:
                        margen = ((Decimal(v_c - g_c) / Decimal(g_c)) * Decimal("100")).quantize(Decimal("0.01"))
                        recomendada = (v_c * 100) > (g_c * 120)
                    else:
                        margen = Decimal("100.00") if v_c > 0 else Decimal("0.00")
                        recomendada = v_c > 0

                    f_fin = BASE_DATE + timedelta(days=feria_inicio_offset[fid] + 1)
                    liq_dt = datetime(f_fin.year, f_fin.month, f_fin.day, 21, 30, tzinfo=timezone.utc)
                    caj_id = caj_ids[fid % len(caj_ids)]

                    yield (
                        str(fid),
                        str(fid),
                        str(caj_id),
                        money_str(v_c),
                        money_str(g_c),
                        money_str(gan_c),
                        str(margen),
                        "t" if recomendada else "f",
                        money_str(asig_c),
                        money_str(bono_c),
                        money_str(fondo_c),
                        liq_dt.isoformat(),
                    )

            c = copy_rows(
                cur,
                "ops.liquidaciones_feria",
                (
                    "id",
                    "feria_id",
                    "liquidada_por_id",
                    "total_ventas",
                    "total_gastos",
                    "ganancia_neta",
                    "porcentaje_margen",
                    "recomendada_volver",
                    "asignacion_por_hermano",
                    "bono_comida_especial",
                    "fondo_comun",
                    "liquidada_en",
                ),
                gen_liquidaciones(),
            )
            print(f"[15/18] ops.liquidaciones_feria: {c:,} filas")

            def gen_cierres_caja():
                deltas_diff = (-5000, -2500, -1500, -1000, -500, 500, 1000)
                for i in range(1, n + 1):
                    fid = i
                    snap_c = ventas_feria_cents[fid]
                    # ~15% con diferencia de caja para auditoría (Vista Admin 3)
                    diff_c = deltas_diff[i % len(deltas_diff)] if i % 7 == 0 else 0
                    contado_c = max(snap_c + diff_c, 0)
                    diff_real_c = contado_c - snap_c

                    f_fin = BASE_DATE + timedelta(days=feria_inicio_offset[fid] + 1)
                    dec_dt = datetime(f_fin.year, f_fin.month, f_fin.day, 20, 45, tzinfo=timezone.utc)
                    resp_id = caj_ids[i % len(caj_ids)]
                    yield (
                        str(i),
                        str(fid),
                        str(resp_id),
                        money_str(contado_c),
                        money_str(snap_c),
                        money_str(diff_real_c),
                        dec_dt.isoformat(),
                    )

            c = copy_rows(
                cur,
                "ops.cierres_caja",
                (
                    "id",
                    "feria_id",
                    "responsable_id",
                    "efectivo_contado",
                    "ventas_registradas_snapshot",
                    "diferencia",
                    "declarado_en",
                ),
                gen_cierres_caja(),
            )
            print(f"[16/18] ops.cierres_caja: {c:,} filas")

            def gen_reservas():
                for i in range(1, n + 1):
                    fid = i if i <= n - 200 else (n + 3 + ((i % 50) * 4))
                    cli_id = 5 if i <= 30 else rng.randint(cliente_min_id, cliente_max_id)
                    did = (i % n) + 1
                    pagada = (i % 2 == 0)
                    tipo_pago = "PAGADA" if pagada else "SIN_PAGAR"

                    f_ini = BASE_DATE + timedelta(days=feria_inicio_offset[fid])
                    creado = datetime(f_ini.year, f_ini.month, f_ini.day, 15, i % 60, tzinfo=timezone.utc)
                    cierre = datetime(f_ini.year, f_ini.month, f_ini.day, 22, 0, tzinfo=timezone.utc)

                    if pagada:
                        expira = "\\N"
                        estado = "ENTREGADA" if fid <= n else "ACTIVA"
                    else:
                        expira_dt = min(creado + timedelta(minutes=90), cierre)
                        expira = expira_dt.isoformat()
                        if fid <= n:
                            estado = "EXPIRADA" if i % 3 != 0 else "ENTREGADA"
                        else:
                            estado = "ACTIVA"

                    yield (
                        str(i),
                        str(fid),
                        str(cli_id),
                        str(did),
                        "1",
                        tipo_pago,
                        estado,
                        expira,
                        creado.isoformat(),
                    )

            c = copy_rows(
                cur,
                "ops.reservas",
                (
                    "id",
                    "feria_id",
                    "cliente_id",
                    "diseno_id",
                    "cantidad",
                    "tipo_pago",
                    "estado",
                    "expira_en",
                    "creado_en",
                ),
                gen_reservas(),
            )
            print(f"[17/18] ops.reservas: {c:,} filas")

            print("[18/18] Sincronizando secuencias y ejecutando ANALYZE...")
            reset_sequences(cur)
            conn.commit()

        conn.autocommit = True
        with conn.cursor() as cur:
            cur.execute("ANALYZE;")

        elapsed = time.perf_counter() - t0
        print(f"\nOK: Seed de {n:,} registros por tabla de dominio completado en {elapsed:.2f}s.")
        print("Cuentas demo (contraseña: Password123!):")
        for _uid, email, _nom, rol_cod in DEMO_USERS:
            print(f"  - {rol_cod:18s} -> {email}")
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def main():
    parser = argparse.ArgumentParser(description="Seed masivo reproducible con COPY (>=100k filas por tabla).")
    parser.add_argument("--rows", type=int, default=100_000, help="Filas base por tabla de dominio (default: 100000)")
    parser.add_argument("--seed", type=int, default=42, help="Semilla aleatoria determinista (default: 42)")
    parser.add_argument(
        "--truncate",
        action="store_true",
        help="Vacía las tablas de dominio antes de insertar (mantiene catálogos fijos).",
    )
    args = parser.parse_args()
    run_seed(n=args.rows, seed_value=args.seed, do_truncate=args.truncate)


if __name__ == "__main__":
    main()