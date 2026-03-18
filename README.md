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