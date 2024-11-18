from dotenv import load_dotenv
import os
import psycopg2
import requests
from datetime import datetime
import pytz 

#GMT
time_zone = pytz.timezone('America/Bogota')

# this loads environment variables
load_dotenv()

# create a connection to database
def get_db_connection():
    try:
        connection_params = {
            "host": os.getenv("dbhost"),
            "database": os.getenv("database"),
            "user": os.getenv("dbuser"),
            "password": os.getenv("dbpassword"),
            "port": os.getenv("port")
        }

        conn = psycopg2.connect(**connection_params)
        conn.autocommit = True
        print(f"Conectado a base de datos en  host: {os.getenv('dbhost')}")
    except Exception as e:
        print(f"Error al conectar a la base de datos: {e}")
        conn = None  # Assign None if connection fails

    return conn

# generate neccesary token to query layers in portal
def generate_token(url):
    payload = {
        "username": os.getenv("portalUsername"),
        "password": os.getenv("portalpassword"),
        "client": "referer",
        "referer": url,
        "expiration": 60,
        "f": "json",
    }

    headers = {"Content-Type": "application/x-www-form-urlencoded"}

    try:
        response = requests.post(os.getenv("tokenUrl"), data=payload, headers=headers)
        response.raise_for_status()
        token = response.json()["token"]
        return token
    except requests.exceptions.RequestException as e:
        print(f"Error generando token: {e}")
        return None

# get features from arcgis portal  as a list
def get_features_from_portal(url, token):
    params = {
        'f': 'json',
        'where': "1=1",
        'outFields': '*',
        'returnGeometry': 'true',
        'token': token
    }


    try:
        response = requests.get(url, params=params)
        data = response.json()
        features = data.get('features', [])
        return features
    
    except Exception as e:
        print(f"Error al obtener características desde el portal: {e}")
        return []


    
predios_list=[]

route_predios= os.getenv("predios")

with open(route_predios,'r') as file:
    for line in file:
        codigo= line.strip()
        if codigo:
            predios_list.append(codigo)

# funtion to clear all tables  
def clean_tables(cursor):
    tables_to_clear = [
        "act_terrenozhg",
        "act_zhg",
    ]

    for table in tables_to_clear:
        cursor.execute(f"DELETE FROM {table};")

    sequences_to_restart = [
        "actterzhgid",
        "actzhgid",
    ]

    for sequence in sequences_to_restart:
        cursor.execute(f"ALTER SEQUENCE {sequence} RESTART WITH 1;")

    print("Tablas borradas correctamente, secuencias reiniciadas")

# function to format feature geometry into postgis multipolygon
def format_to_postgis(coordinates):
    multipolygon_string = "MULTIPOLYGON("
    for polygon_coords in coordinates:
        polygon_string = "(("
        for coord in polygon_coords:
            point_string = " ".join(str(c) for c in coord)
            polygon_string += f"{point_string},"
        # Remove the trailing comma and close the polygon
        polygon_string = polygon_string[:-1] + ")), "
        multipolygon_string += polygon_string
    # Remove the trailing comma and close the multipolygon
    multipolygon_string = multipolygon_string[:-2] + ")"
    return multipolygon_string

# function to insrt terrains and its corresponding constructions
def zhg_transaction(zhg_features, cursor, log_file):
    inserted_zhg = 0

    def get_attribute(layer, attribute_name, default):
        if attribute_name in layer["attributes"]:
            if layer["attributes"][attribute_name] is not None:
                return layer["attributes"][attribute_name]
        return default

    for zhg in zhg_features:
        clase = '01' #get_attribute(zhg, "CLASE", '01')
        if clase == '00':
            clase_suelo = 2
        else:
            clase_suelo = 1

        num_zona = get_attribute(zhg, "cod_zhg", "0")
        if num_zona == 0:
            num_zona = 0
        else:
            num_zona = num_zona

        valor = get_attribute(zhg, "valor_m2", 0) 

        if zhg["geometry"] is not None:
            actterrenogeo = zhg["geometry"]["rings"]
        else:
            # Manejar el caso donde zhg["geometry"] es None
            actterrenogeo = None
            print("zhg['geometry'] es None")
            continue

        geometry = format_to_postgis(actterrenogeo)

        insert_zhg= f"""INSERT INTO public.act_zhg
            (sueloid, actzhgnum, actzhggeo, actzhgvalm, geomproy)
            VALUES({clase_suelo}, {num_zona}, ST_Transform(ST_MakeValid(ST_GeomFromText('{geometry}', 9377)), 4326), {valor}, ST_Force3D(ST_MakeValid(ST_GeomFromText('{geometry}', 9377))));"""
            
        try:
            cursor.execute(insert_zhg)
            inserted_zhg += 1
        except Exception as e:
            print(
                f"Error en INSERT en tabla act_zhg con la sentencia SQL: {insert_zhg}",e)
            write_log(log_file, f"Error en INSERT en tabla act_zhg con la sentencia SQL: {insert_zhg}",e)


    print(f"Zonas Homogéneas insertadas: {inserted_zhg}")
    write_log(log_file, f"Zonas Homogéneas insertadas: {inserted_zhg}")


# logger
def create_log():
    log_folder= os.getenv("log_folder")
    if not os.path.exists(log_folder):
        os.makedirs(log_folder)
    
    now = datetime.now(time_zone)
    timestamp = now.strftime("%Y-%m-%d_%H-%M-%S")
    log_file = f"zhg_{timestamp}.txt"

    log_file_path = os.path.join(log_folder, log_file)
    open(log_file_path, 'a').close()
    return log_file_path

# write log
def write_log(log_file, result, error=None):
     with open(log_file, "a") as file:
        if error:
            file.write(f"{datetime.now(time_zone)}: {result}. Error: {error}\n")
        else:
            file.write(f"{datetime.now(time_zone)}: {result}\n")


def insert_features_to_db():
    
    conn = get_db_connection()
    cur = conn.cursor()



    # create log file
    log_file = create_log()

    write_log(log_file,f"Inicio de Sincronización de las Zonas Homogéneas Geoeconómicas")


    # clean tables from db before inserting.
    clean_tables(cur)


    zhg_url = os.getenv("featureZhgQueryUrl")

    # get features from portal layers

    zhg_features = get_features_from_portal(zhg_url, generate_token(zhg_url))
    

    write_log(log_file, f"Total zonas en la GDB: {len(zhg_url)}" )
    print(f"Total zonas en la GDB: {len(zhg_url)}")

    zhg_transaction(zhg_features, cur, log_file)

    write_log(log_file,f"Fin de Sincronización de las Zonas Homogéneas Geoeconómicas")
    update_procesos= f"""update public.procesos set procesos_fechafin =now(), procesos_estado ='F' where procesos_id =23;"""
    cur.execute(update_procesos)
    update_procesoslog=f"""update public.procesoslog set procesoslog_fechafin= now() where procesoslog_id in (
    select p.procesoslog_id 
    from public.procesoslog p 
    where procesos_id=23
    order by p.procesoslog_id desc 
    limit 1);"""
    cur.execute(update_procesoslog)
insert_features_to_db()
