#!/usr/bin/env python3
"""Respaldo automatico de una carpeta local hacia Amazon S3."""

from __future__ import annotations

import argparse
from datetime import datetime
from pathlib import Path
from typing import Iterable

import boto3
from botocore.exceptions import BotoCoreError, ClientError

from metricas_custom import NAMESPACE_POR_DEFECTO, publicar_metrica_backup


def analizar_argumentos() -> argparse.Namespace:
    analizador = argparse.ArgumentParser(
        description="Sube todos los archivos de una carpeta local a S3 usando una carpeta con fecha."
    )
    analizador.add_argument(
        "--carpeta-local",
        required=True,
        help="Ruta de la carpeta local que se desea respaldar.",
    )
    analizador.add_argument(
        "--bucket",
        required=True,
        help="Nombre del bucket de S3 destino.",
    )
    analizador.add_argument(
        "--prefijo-base",
        default="",
        help="Prefijo base opcional en S3 (por ejemplo: backups).",
    )
    analizador.add_argument(
        "--publicar-metricas",
        action="store_true",
        help="Publica metricas de resultado del backup en CloudWatch.",
    )
    analizador.add_argument(
        "--namespace",
        default=NAMESPACE_POR_DEFECTO,
        help=f"Namespace de metricas en CloudWatch (default: {NAMESPACE_POR_DEFECTO}).",
    )
    analizador.add_argument(
        "--region-cloudwatch",
        default=None,
        help="Region opcional para publicar metricas de CloudWatch.",
    )
    return analizador.parse_args()


def iterar_archivos(carpeta: Path) -> Iterable[Path]:
    for ruta in carpeta.rglob("*"):
        if ruta.is_file():
            yield ruta


def construir_clave_s3(
    ruta_archivo: Path, carpeta_raiz: Path, carpeta_fecha: str, prefijo_base: str
) -> str:
    ruta_relativa = ruta_archivo.relative_to(carpeta_raiz).as_posix()
    partes = [parte.strip("/") for parte in [prefijo_base, carpeta_fecha, ruta_relativa] if parte]
    return "/".join(partes)


def main() -> int:
    argumentos = analizar_argumentos()
    carpeta_local = Path(argumentos.carpeta_local).expanduser().resolve()

    if not carpeta_local.exists() or not carpeta_local.is_dir():
        print(f"Error: la carpeta local no existe o no es valida: {carpeta_local}")
        return 1

    carpeta_fecha = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    cliente_s3 = boto3.client("s3")

    archivos = list(iterar_archivos(carpeta_local))
    if not archivos:
        print(f"No se encontraron archivos para subir en: {carpeta_local}")
        return 0

    print(f"Iniciando respaldo de {len(archivos)} archivo(s) hacia s3://{argumentos.bucket}/")
    print(f"Carpeta con fecha: {carpeta_fecha}")

    subidos = 0
    for ruta_archivo in archivos:
        clave = construir_clave_s3(
            ruta_archivo, carpeta_local, carpeta_fecha, argumentos.prefijo_base
        )
        try:
            cliente_s3.upload_file(str(ruta_archivo), argumentos.bucket, clave)
            subidos += 1
            print(f"Subido: {ruta_archivo} -> s3://{argumentos.bucket}/{clave}")
        except (BotoCoreError, ClientError) as exc:
            print(f"Error al subir {ruta_archivo}: {exc}")

    exito = subidos == len(archivos)
    print(f"Respaldo finalizado. Archivos subidos: {subidos}/{len(archivos)}")

    if argumentos.publicar_metricas:
        publicar_ok = publicar_metrica_backup(
            exito=exito,
            archivos_subidos=subidos,
            archivos_totales=len(archivos),
            bucket=argumentos.bucket,
            namespace=argumentos.namespace,
            region=argumentos.region_cloudwatch,
        )
        if publicar_ok:
            print("Metricas de backup publicadas en CloudWatch.")

    return 0 if exito else 2


if __name__ == "__main__":
    raise SystemExit(main())
