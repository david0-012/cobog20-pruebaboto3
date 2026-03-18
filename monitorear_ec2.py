#!/usr/bin/env python3
"""Lista y monitorea instancias EC2 mostrando datos clave."""

from __future__ import annotations

import argparse
import time
from datetime import datetime
from typing import Dict, Iterable, List

import boto3
from botocore.exceptions import BotoCoreError, ClientError


def analizar_argumentos() -> argparse.Namespace:
    analizador = argparse.ArgumentParser(
        description="Lista y monitorea instancias EC2 mostrando ID, estado, tipo e IP publica."
    )
    analizador.add_argument(
        "--region",
        default=None,
        help="Region AWS opcional (si no se envia, usa la configurada por defecto).",
    )
    analizador.add_argument(
        "--monitorear",
        action="store_true",
        help="Si se activa, consulta las instancias periodicamente.",
    )
    analizador.add_argument(
        "--intervalo",
        type=int,
        default=30,
        help="Segundos entre consultas cuando se usa --monitorear (default: 30).",
    )
    analizador.add_argument(
        "--estado",
        choices=["pending", "running", "shutting-down", "terminated", "stopping", "stopped"],
        default=None,
        help="Filtra por estado de instancia EC2.",
    )
    return analizador.parse_args()


def obtener_instancias(ec2_client, estado: str | None = None) -> List[Dict[str, str]]:
    resultados: List[Dict[str, str]] = []
    paginador = ec2_client.get_paginator("describe_instances")
    argumentos_paginador = {}

    if estado:
        argumentos_paginador["Filters"] = [
            {"Name": "instance-state-name", "Values": [estado]}
        ]

    for pagina in paginador.paginate(**argumentos_paginador):
        for reservacion in pagina.get("Reservations", []):
            for instancia in reservacion.get("Instances", []):
                resultados.append(
                    {
                        "instance_id": instancia.get("InstanceId", "N/A"),
                        "estado": instancia.get("State", {}).get("Name", "N/A"),
                        "tipo": instancia.get("InstanceType", "N/A"),
                        "ip_publica": instancia.get("PublicIpAddress", "Sin IP publica"),
                    }
                )

    return resultados


def imprimir_tabla(instancias: Iterable[Dict[str, str]]) -> None:
    filas = list(instancias)
    encabezados = ["Instance ID", "Estado", "Tipo de instancia", "IP publica"]

    if not filas:
        print("No se encontraron instancias EC2 en la cuenta/region seleccionada.")
        return

    anchos = [
        max(len(encabezados[0]), *(len(fila["instance_id"]) for fila in filas)),
        max(len(encabezados[1]), *(len(fila["estado"]) for fila in filas)),
        max(len(encabezados[2]), *(len(fila["tipo"]) for fila in filas)),
        max(len(encabezados[3]), *(len(fila["ip_publica"]) for fila in filas)),
    ]

    separador = "+-" + "-+-".join("-" * ancho for ancho in anchos) + "-+"
    print(separador)
    print(
        "| "
        + " | ".join(
            texto.ljust(ancho)
            for texto, ancho in zip(encabezados, anchos)
        )
        + " |"
    )
    print(separador)

    for fila in filas:
        print(
            "| "
            + " | ".join(
                [
                    fila["instance_id"].ljust(anchos[0]),
                    fila["estado"].ljust(anchos[1]),
                    fila["tipo"].ljust(anchos[2]),
                    fila["ip_publica"].ljust(anchos[3]),
                ]
            )
            + " |"
        )

    print(separador)


def ejecutar_consulta(ec2_client, estado: str | None = None) -> int:
    try:
        instancias = obtener_instancias(ec2_client, estado)
    except (BotoCoreError, ClientError) as exc:
        print(f"Error consultando EC2: {exc}")
        return 1

    print(f"Consulta: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    if estado:
        print(f"Filtro de estado: {estado}")
    imprimir_tabla(instancias)
    return 0


def main() -> int:
    argumentos = analizar_argumentos()

    if argumentos.monitorear and argumentos.intervalo <= 0:
        print("Error: el intervalo debe ser mayor a 0 segundos.")
        return 1

    ec2_client = boto3.client("ec2", region_name=argumentos.region)

    if not argumentos.monitorear:
        return ejecutar_consulta(ec2_client, argumentos.estado)

    print(
        "Monitoreo activo. Presiona Ctrl+C para detener. "
        f"Intervalo: {argumentos.intervalo} segundo(s)."
    )
    while True:
        codigo = ejecutar_consulta(ec2_client, argumentos.estado)
        if codigo != 0:
            return codigo
        print()
        time.sleep(argumentos.intervalo)


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        print("\nMonitoreo detenido por el usuario.")
        raise SystemExit(0)
