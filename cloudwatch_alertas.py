#!/usr/bin/env python3
"""Crea o actualiza alertas simples de CloudWatch."""

from __future__ import annotations

import argparse
from typing import List

import boto3
from botocore.exceptions import BotoCoreError, ClientError

from metricas_custom import NAMESPACE_POR_DEFECTO


def analizar_argumentos() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Crea/actualiza alarmas de CloudWatch para EC2 CPU y errores de backup."
    )
    parser.add_argument(
        "--region",
        default=None,
        help="Region para CloudWatch y metricas EC2 (default: perfil actual).",
    )
    parser.add_argument(
        "--instance-ids",
        nargs="*",
        default=[],
        help="Lista de Instance IDs para crear alarma de CPU. Ej: i-123 i-456",
    )
    parser.add_argument(
        "--namespace",
        default=NAMESPACE_POR_DEFECTO,
        help=f"Namespace de metricas custom (default: {NAMESPACE_POR_DEFECTO}).",
    )
    parser.add_argument(
        "--bucket",
        default=None,
        help="Bucket para dimensionar alarma de backup (opcional, recomendado).",
    )
    parser.add_argument(
        "--sns-topic-arn",
        default=None,
        help="ARN SNS opcional para notificaciones de alarma.",
    )
    return parser.parse_args()


def _acciones(sns_topic_arn: str | None) -> List[str]:
    return [sns_topic_arn] if sns_topic_arn else []


def crear_alarma_cpu_ec2(
    cloudwatch,
    instance_id: str,
    sns_topic_arn: str | None = None,
) -> str:
    nombre = f"Alarma-EC2-CPU-Alta-{instance_id}"
    acciones = _acciones(sns_topic_arn)

    cloudwatch.put_metric_alarm(
        AlarmName=nombre,
        AlarmDescription="CPUUtilization mayor a 80% durante 5 minutos",
        ActionsEnabled=bool(acciones),
        AlarmActions=acciones,
        OKActions=acciones,
        MetricName="CPUUtilization",
        Namespace="AWS/EC2",
        Statistic="Average",
        Dimensions=[{"Name": "InstanceId", "Value": instance_id}],
        Period=300,
        EvaluationPeriods=1,
        Threshold=80.0,
        ComparisonOperator="GreaterThanThreshold",
        TreatMissingData="missing",
        Unit="Percent",
    )

    return nombre


def crear_alarma_backup_error(
    cloudwatch,
    namespace: str,
    bucket: str | None,
    sns_topic_arn: str | None = None,
) -> str:
    sufijo = bucket if bucket else "Global"
    nombre = f"Alarma-Backup-Errores-{sufijo}"
    acciones = _acciones(sns_topic_arn)

    dimensiones = [{"Name": "Componente", "Value": "backup_to_s3"}]
    if bucket:
        dimensiones.append({"Name": "Bucket", "Value": bucket})

    cloudwatch.put_metric_alarm(
        AlarmName=nombre,
        AlarmDescription="BackupError mayor a 0 en ultima ventana de evaluacion",
        ActionsEnabled=bool(acciones),
        AlarmActions=acciones,
        OKActions=acciones,
        MetricName="BackupError",
        Namespace=namespace,
        Statistic="Sum",
        Dimensions=dimensiones,
        Period=300,
        EvaluationPeriods=1,
        Threshold=0.0,
        ComparisonOperator="GreaterThanThreshold",
        TreatMissingData="notBreaching",
        Unit="Count",
    )

    return nombre


def main() -> int:
    args = analizar_argumentos()
    cloudwatch = boto3.client("cloudwatch", region_name=args.region)

    creadas: List[str] = []

    try:
        for instance_id in args.instance_ids:
            creadas.append(crear_alarma_cpu_ec2(cloudwatch, instance_id, args.sns_topic_arn))

        creadas.append(
            crear_alarma_backup_error(
                cloudwatch,
                namespace=args.namespace,
                bucket=args.bucket,
                sns_topic_arn=args.sns_topic_arn,
            )
        )
    except (BotoCoreError, ClientError) as exc:
        print(f"Error creando alarmas en CloudWatch: {exc}")
        return 1

    if not args.instance_ids:
        print("No se recibieron instance IDs, solo se creo la alarma de backup.")

    print("Alarmas creadas/actualizadas correctamente:")
    for alarma in creadas:
        print(f"- {alarma}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
