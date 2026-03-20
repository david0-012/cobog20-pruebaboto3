#!/usr/bin/env python3
"""Escanea recursos AWS y genera inventario consolidado."""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List

import boto3
from botocore.exceptions import BotoCoreError, ClientError

from metricas_custom import NAMESPACE_POR_DEFECTO, PublicadorMetricasCloudWatch


def analizar_argumentos() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Escanea recursos de AWS (EC2, S3, RDS, Lambda y VPC) y genera un inventario."
        )
    )
    parser.add_argument(
        "--region",
        default=None,
        help="Region AWS para servicios regionales (default: la configurada en perfil).",
    )
    parser.add_argument(
        "--salida-json",
        default=None,
        help="Ruta de salida para guardar inventario en JSON (opcional).",
    )
    parser.add_argument(
        "--publicar-metricas",
        action="store_true",
        help="Publica metricas de conteo por servicio en CloudWatch.",
    )
    parser.add_argument(
        "--namespace",
        default=NAMESPACE_POR_DEFECTO,
        help=f"Namespace de metricas CloudWatch (default: {NAMESPACE_POR_DEFECTO}).",
    )
    return parser.parse_args()


def _serializar_fecha(valor: Any) -> str:
    if isinstance(valor, datetime):
        return valor.astimezone(timezone.utc).isoformat()
    return str(valor)


def _cliente(servicio: str, region: str | None):
    return boto3.client(servicio, region_name=region)


def _colectar_ec2(region: str | None) -> Dict[str, Any]:
    ec2 = _cliente("ec2", region)
    instancias: List[Dict[str, Any]] = []

    paginator = ec2.get_paginator("describe_instances")
    for pagina in paginator.paginate():
        for reservacion in pagina.get("Reservations", []):
            for instancia in reservacion.get("Instances", []):
                instancias.append(
                    {
                        "instance_id": instancia.get("InstanceId"),
                        "estado": instancia.get("State", {}).get("Name"),
                        "tipo": instancia.get("InstanceType"),
                        "ip_publica": instancia.get("PublicIpAddress"),
                        "launch_time": _serializar_fecha(instancia.get("LaunchTime")),
                    }
                )

    return {"total": len(instancias), "items": instancias}


def _colectar_s3() -> Dict[str, Any]:
    s3 = boto3.client("s3")
    respuesta = s3.list_buckets()
    buckets = []

    for bucket in respuesta.get("Buckets", []):
        buckets.append(
            {
                "nombre": bucket.get("Name"),
                "fecha_creacion": _serializar_fecha(bucket.get("CreationDate")),
            }
        )

    return {"total": len(buckets), "items": buckets}


def _colectar_rds(region: str | None) -> Dict[str, Any]:
    rds = _cliente("rds", region)
    instances = []

    paginator = rds.get_paginator("describe_db_instances")
    for pagina in paginator.paginate():
        for db in pagina.get("DBInstances", []):
            instances.append(
                {
                    "identifier": db.get("DBInstanceIdentifier"),
                    "motor": db.get("Engine"),
                    "estado": db.get("DBInstanceStatus"),
                    "clase": db.get("DBInstanceClass"),
                    "endpoint": (db.get("Endpoint") or {}).get("Address"),
                }
            )

    return {"total": len(instances), "items": instances}


def _colectar_lambda(region: str | None) -> Dict[str, Any]:
    lam = _cliente("lambda", region)
    funciones = []

    paginator = lam.get_paginator("list_functions")
    for pagina in paginator.paginate():
        for funcion in pagina.get("Functions", []):
            funciones.append(
                {
                    "nombre": funcion.get("FunctionName"),
                    "runtime": funcion.get("Runtime"),
                    "handler": funcion.get("Handler"),
                    "timeout": funcion.get("Timeout"),
                    "memoria": funcion.get("MemorySize"),
                    "ultima_modificacion": funcion.get("LastModified"),
                }
            )

    return {"total": len(funciones), "items": funciones}


def _colectar_vpc(region: str | None) -> Dict[str, Any]:
    ec2 = _cliente("ec2", region)

    vpcs = ec2.describe_vpcs().get("Vpcs", [])
    subnets = ec2.describe_subnets().get("Subnets", [])
    security_groups = ec2.describe_security_groups().get("SecurityGroups", [])

    resultado = {
        "vpcs": [
            {
                "vpc_id": vpc.get("VpcId"),
                "cidr": vpc.get("CidrBlock"),
                "estado": vpc.get("State"),
                "is_default": vpc.get("IsDefault"),
            }
            for vpc in vpcs
        ],
        "subredes": [
            {
                "subnet_id": subnet.get("SubnetId"),
                "vpc_id": subnet.get("VpcId"),
                "cidr": subnet.get("CidrBlock"),
                "zona": subnet.get("AvailabilityZone"),
            }
            for subnet in subnets
        ],
        "security_groups": [
            {
                "group_id": sg.get("GroupId"),
                "vpc_id": sg.get("VpcId"),
                "nombre": sg.get("GroupName"),
                "descripcion": sg.get("Description"),
            }
            for sg in security_groups
        ],
    }

    return {
        "total_vpcs": len(resultado["vpcs"]),
        "total_subredes": len(resultado["subredes"]),
        "total_security_groups": len(resultado["security_groups"]),
        "items": resultado,
    }


def _imprimir_resumen(inventario: Dict[str, Any], region: str | None) -> None:
    region_label = region or "default"
    filas = [
        ("EC2", str(inventario["ec2"]["total"])),
        ("S3", str(inventario["s3"]["total"])),
        ("RDS", str(inventario["rds"]["total"])),
        ("Lambda", str(inventario["lambda"]["total"])),
        ("VPC", str(inventario["vpc"]["total_vpcs"])),
        ("Subredes", str(inventario["vpc"]["total_subredes"])),
        ("SecurityGroups", str(inventario["vpc"]["total_security_groups"])),
    ]

    col1 = max(len("Servicio"), *(len(r[0]) for r in filas))
    col2 = max(len("Total"), *(len(r[1]) for r in filas))

    separador = "+-" + "-" * col1 + "-+-" + "-" * col2 + "-+"
    print(f"Inventario AWS (region: {region_label})")
    print(separador)
    print(f"| {'Servicio'.ljust(col1)} | {'Total'.ljust(col2)} |")
    print(separador)
    for servicio, total in filas:
        print(f"| {servicio.ljust(col1)} | {total.ljust(col2)} |")
    print(separador)


def _guardar_json(inventario: Dict[str, Any], ruta_salida: str) -> None:
    ruta = Path(ruta_salida).expanduser().resolve()
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(json.dumps(inventario, ensure_ascii=True, indent=2), encoding="utf-8")
    print(f"Inventario guardado en: {ruta}")


def _publicar_metricas_inventario(inventario: Dict[str, Any], region: str | None, namespace: str) -> None:
    publicador = PublicadorMetricasCloudWatch(namespace=namespace, region=region)
    dims = {"Componente": "inventario_aws", "Region": region or "default"}

    metricas = [
        {"nombre": "InventarioEC2Total", "valor": inventario["ec2"]["total"], "dimensiones": dims},
        {"nombre": "InventarioS3Total", "valor": inventario["s3"]["total"], "dimensiones": dims},
        {"nombre": "InventarioRDSTotal", "valor": inventario["rds"]["total"], "dimensiones": dims},
        {"nombre": "InventarioLambdaTotal", "valor": inventario["lambda"]["total"], "dimensiones": dims},
        {"nombre": "InventarioVPCTotal", "valor": inventario["vpc"]["total_vpcs"], "dimensiones": dims},
        {
            "nombre": "InventarioSubredesTotal",
            "valor": inventario["vpc"]["total_subredes"],
            "dimensiones": dims,
        },
        {
            "nombre": "InventarioSecurityGroupsTotal",
            "valor": inventario["vpc"]["total_security_groups"],
            "dimensiones": dims,
        },
    ]

    publicador.publicar_metricas(metricas)
    print(f"Metricas publicadas en CloudWatch namespace: {namespace}")


def _colectar_servicio(nombre: str, funcion, inventario: Dict[str, Any], errores: List[Dict[str, str]]) -> None:
    try:
        inventario[nombre] = funcion()
    except (BotoCoreError, ClientError) as exc:
        inventario[nombre] = {"total": 0, "items": []}
        errores.append({"servicio": nombre, "error": str(exc)})


def main() -> int:
    args = analizar_argumentos()

    inventario: Dict[str, Any] = {
        "metadata": {
            "timestamp_utc": datetime.now(timezone.utc).isoformat(),
            "region": args.region or "default",
        }
    }
    errores: List[Dict[str, str]] = []

    _colectar_servicio("ec2", lambda: _colectar_ec2(args.region), inventario, errores)
    _colectar_servicio("s3", _colectar_s3, inventario, errores)
    _colectar_servicio("rds", lambda: _colectar_rds(args.region), inventario, errores)
    _colectar_servicio("lambda", lambda: _colectar_lambda(args.region), inventario, errores)
    _colectar_servicio("vpc", lambda: _colectar_vpc(args.region), inventario, errores)

    inventario["errores"] = errores

    _imprimir_resumen(inventario, args.region)

    if args.salida_json:
        _guardar_json(inventario, args.salida_json)

    if args.publicar_metricas:
        try:
            _publicar_metricas_inventario(inventario, args.region, args.namespace)
        except (BotoCoreError, ClientError) as exc:
            print(f"No se pudieron publicar metricas de inventario: {exc}")
            return 2

    if errores:
        print("Advertencia: algunos servicios fallaron durante el escaneo.")
        for err in errores:
            print(f"- {err['servicio']}: {err['error']}")
        return 3

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
