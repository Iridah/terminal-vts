# VTS — Vacadari Terminal System

Sistema de gestión de inventario/tienda de Vacadari (Django), en producción sobre Thunderbluff. En pivote hacia **ERPVS** (`/mnt/storage/proyectos/ERPVS/`), pero VTS sigue siendo el sistema real que usa la tienda mientras dura la transición — no se toca su lógica de negocio salvo bugfix o seguridad.

## Despliegue

VTS corre como servicio systemd, no en Docker (el `docker-compose.yml`/`dockerfile` de este repo son de una arquitectura anterior, abandonada — cualquier contenedor `vts_martillo_vil` que aparezca corriendo es un huérfano y debe eliminarse, no es el sistema real).

```
systemctl status vts.service       # gunicorn, puerto 8000
systemctl restart vts.service      # requiere sudo
```

`martillo_vil/settings.py` carga configuración vía `python-dotenv` desde `.env` en cada arranque de proceso — un `kill -HUP <pid del master gunicorn>` recarga workers y relee `.env` sin necesidad de sudo/systemctl, siempre que el proceso corra con tu mismo usuario.

## Arquitectura

- **`dashboard/`** — única app Django real. Modelos centrales: `AuditoriaVTS` (producto/familia) y `VarianteVTS` (variantes por SKU). `sumup_item_id` en `AuditoriaVTS` preserva el Item id de SumUp entre exports para no duplicar catálogo al resubir.
- **`dashboard/sargerite.py`** — "Escudo de Iridah": valida rol Boss contra una llave física en `/mnt/VTSCORE/vts_root.key`, comparada contra `SARGERITE_EXPECTED_HASH` del `.env` (es un valor plano compartido, no un hash criptográfico real pese al nombre).
- **Naaju/Xaequus** (`guardianes/` en ERPVS tiene el equivalente; en VTS vive embebido) — interruptor de hombre muerto: si el token físico desaparece, dispara respaldo de emergencia.
- **`dashboard/management/commands/{exportar,importar}_sumup.py`** — puente CSV con SumUp (formato "Carga masiva"), portado a ERPVS en `puente_sumup/` con mejoras (nunca auto-crea productos, puebla `Barcode`).

## Seguridad (ver `changelog.md` para el detalle completo)

El `.env` de este repo quedó expuesto en el historial público de GitHub (`terminal-vts`) desde mayo-2026 hasta que se detectó y remedió el 25-ago-2026: `SECRET_KEY` rotada, historial reescrito (`git filter-repo`), token de Telegram y credenciales B2 regeneradas, B2 separado del bucket que compartía con ERPVS. `.env` nunca debe volver a comitearse — ya está en `.gitignore`, pero eso no protege historial ya empujado.

## Roadmap

Ver `changelog.md` para el historial de versiones. No hay roadmap activo propio de VTS — las mejoras nuevas de producto van a ERPVS; VTS solo recibe bugfix y hardening mientras dura la transición.
