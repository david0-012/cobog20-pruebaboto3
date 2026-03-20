#!/usr/bin/env python3
"""Utilidades para publicar metricas personalizadas en CloudWatch."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Dict, Iterable, List, Optional

import boto3
from botocore.exceptions import BotoCoreError, ClientError

NAMESPACE_POR_DEFECTO = "InventarioAWS/Monitoreo"


class PublicadorMetricasCloudWatch:
    """Publica metricas custom en lotes pequenos para simplificar integraciones."""

    def __init__(self, namespace: str = NAMESPACE_POR_DEFECTO, region: str | None = None) -> None:
        self.namespace = namespace
        self.cloudwatch = boto3.client("cloudwatch", region_name=region)

    @staticmethod
    def _normalizar_dimensiones(dimensiones: Optional[Dict[str, str]]) -> List[Dict[str, str]]:
        if not dimensiones:
            return []

        resultado: List[Dict[str, str]] = []
        for clave, valor in dimensiones.items():
            if valor is None:
                continue
            resultado.append({"Name": str(clave), "Value": str(valor)})
        return resultado

    def publicar_metrica(
        self,
        nombre: str,
        valor: float,
        unidad: str = "Count",
        dimensiones: Optional[Dict[str, str]] = None,
        timestamp: datetime | None = None,
    ) -> None:
        """Publica una metrica individual con tipo float."""
        punto = {
            "MetricName": nombre,
            "Value": float(valor),
            "Unit": unidad,
            "Timestamp": timestamp or datetime.now(timezone.utc),
            "Dimensions": self._normalizar_dimensiones(dimensiones),
        }
        self.cloudwatch.put_metric_data(Namespace=self.namespace, MetricData=[punto])

    def publicar_metricas(self, metricas: Iterable[Dict]) -> None:
        """Publica hasta 20 metricas por llamada segun limite de CloudWatch."""
        lote: List[Dict] = []

        for metrica in metricas:
            lote.append(
                {
                    "MetricName": metrica["nombre"],
                    "Value": float(metrica["valor"]),
                    "Unit": metrica.get("unidad", "Count"),
                    "Timestamp": metrica.get("timestamp", datetime.now(timezone.utc)),
                    "Dimensions": self._normalizar_dimensiones(metrica.get("dimensiones")),
                }
            )
            if len(lote) == 20:
                self.cloudwatch.put_metric_data(Namespace=self.namespace, MetricData=lote)
                lote = []

        if lote:
            self.cloudwatch.put_metric_data(Namespace=self.namespace, MetricData=lote)


def publicar_metrica_backup(
    exito: bool,
    archivos_subidos: int,
    archivos_totales: int,
    bucket: str,
    namespace: str = NAMESPACE_POR_DEFECTO,
    region: str | None = None,
) -> bool:
    """Publica metricas de backup. Devuelve True si la publicacion fue exitosa."""
    publicador = PublicadorMetricasCloudWatch(namespace=namespace, region=region)

    dimensiones = {
        "Componente": "backup_to_s3",
        "Bucket": bucket,
    }

    metricas = [
        {
            "nombre": "BackupSuccess",
            "valor": 1 if exito else 0,
            "unidad": "Count",
            "dimensiones": dimensiones,
        },
        {
            "nombre": "BackupError",
            "valor": 0 if exito else 1,
            "unidad": "Count",
            "dimensiones": dimensiones,
        },
        {
            "nombre": "BackupFilesUploaded",
            "valor": archivos_subidos,
            "unidad": "Count",
            "dimensiones": dimensiones,
        },
        {
            "nombre": "BackupFilesTotal",
            "valor": archivos_totales,
            "unidad": "Count",
            "dimensiones": dimensiones,
        },
    ]

    try:
        publicador.publicar_metricas(metricas)
        return True
    except (BotoCoreError, ClientError) as exc:
        print(f"No se pudo publicar metricas de backup en CloudWatch: {exc}")
        return False
