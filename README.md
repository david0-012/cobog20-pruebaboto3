# cobog20-pruebaboto3

Desafio 1: respaldo automatico de una carpeta local hacia S3.

## Requisitos

- Python 3.8+
- `boto3` instalado
- Credenciales AWS configuradas (por ejemplo en `~/.aws/credentials`)

## Script

El archivo `backup_to_s3.py`:

- Escanea una carpeta local de forma recursiva.
- Sube todos los archivos a S3.
- Crea una carpeta (prefijo) con fecha y hora en el bucket.

## Uso

```bash
python backup_to_s3.py --carpeta-local ./mi_carpeta --bucket mi-bucket
```

Opcionalmente puedes agregar un prefijo base:

```bash
python backup_to_s3.py --carpeta-local ./mi_carpeta --bucket mi-bucket --prefijo-base backups
```
```bash
python backup_to_s3.py --carpeta-local ./documentos_ej1 --bucket bucket-ejercicio17-1 --prefijo-base backups
```

Esto genera rutas como:

```text
s3://mi-bucket/backups/2026-03-18_12-30-45/archivo.txt
```

## Desafio 2

Crear un script que liste y monitoree instancias EC2.

El archivo `monitorear_ec2.py` muestra:

- Instance ID
- Estado
- Tipo de instancia
- IP publica

### Uso

Consulta unica:

```bash
python monitorear_ec2.py
```

Consulta unica en una region especifica:

```bash
python monitorear_ec2.py --region us-east-1
```

Monitoreo continuo (cada 30 segundos):

```bash
python monitorear_ec2.py --monitorear
```

Monitoreo continuo con intervalo personalizado:

```bash
python monitorear_ec2.py --monitorear --intervalo 15 --region us-east-1
```

Filtrar por estado (ejemplo: solo instancias running):

```bash
python monitorear_ec2.py --estado running
```

Filtrar por estado y monitorear:

```bash
python monitorear_ec2.py --monitorear --intervalo 15 --estado stopped
```

## Desafio 3

Crear un script que escanee la cuenta AWS y genere inventario.

El archivo `inventario_aws.py` permite:

- Escanear EC2, S3, RDS, Lambda y red (VPC/Subredes/Security Groups).
- Imprimir un resumen de conteos por servicio en consola.
- Guardar inventario completo en JSON (opcional).
- Publicar metricas personalizadas por servicio en CloudWatch (opcional).

### Uso

Inventario en consola:

```bash
python inventario_aws.py --region us-east-1
```

Inventario en consola y JSON:

```bash
python inventario_aws.py --region us-east-1 --salida-json ./salidas/inventario.json
```

Inventario + publicacion de metricas custom:

```bash
python inventario_aws.py --region us-east-1 --publicar-metricas --namespace InventarioAWS/Monitoreo
```

## Desafio 4

Sistema simple de alertas con CloudWatch.

El archivo `cloudwatch_alertas.py` crea o actualiza:

- Alarma de CPU alta para instancias EC2 (`CPUUtilization > 80%` durante 5 minutos).
- Alarma de errores de backup usando metrica custom `BackupError`.

### Uso

Crear alarma de backup y alarmas CPU para instancias especificas:

```bash
python cloudwatch_alertas.py --region us-east-1 --instance-ids i-0123456789abcdef0 i-0fedcba9876543210 --bucket mi-bucket
```

Agregar notificaciones SNS a las alarmas:

```bash
python cloudwatch_alertas.py --region us-east-1 --instance-ids i-0123456789abcdef0 --bucket mi-bucket --sns-topic-arn arn:aws:sns:us-east-1:123456789012:mi-topic
```

## Metricas Personalizadas desde Python

El archivo `metricas_custom.py` contiene utilidades reutilizables para publicar metricas en CloudWatch.

Se integra automaticamente con `backup_to_s3.py` mediante flags opcionales.

### Backup con metricas

```bash
python backup_to_s3.py --carpeta-local ./documentos_ej1 --bucket bucket-ejercicio17-1 --prefijo-base backups --publicar-metricas --namespace InventarioAWS/Monitoreo --region-cloudwatch us-east-1
```

Metricas emitidas por el backup:

- `BackupSuccess`
- `BackupError`
- `BackupFilesUploaded`
- `BackupFilesTotal`

## Permisos IAM Minimos Sugeridos

Para ejecutar estos scripts se recomienda una politica con permisos de lectura y monitoreo:

- `ec2:DescribeInstances`
- `ec2:DescribeVpcs`
- `ec2:DescribeSubnets`
- `ec2:DescribeSecurityGroups`
- `s3:ListAllMyBuckets`
- `s3:PutObject` (para backup)
- `rds:DescribeDBInstances`
- `lambda:ListFunctions`
- `cloudwatch:PutMetricData`
- `cloudwatch:PutMetricAlarm`