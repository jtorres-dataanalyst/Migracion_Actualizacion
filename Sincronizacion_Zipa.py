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
def get_features_from_portal(url, token, manzana_filter):
    params = {
        'f': 'json',
        'where': "1=1",
        'outFields': '*',
        'returnGeometry': 'true',
        'token': token
    }

    codigo_inicio = str(manzana_filter[0]) if isinstance(manzana_filter, list) else str(manzana_filter)
    params['where'] = f"codigo LIKE '{codigo_inicio}%'"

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
        "act_objetoconstruccion",
        "act_grupocalificacion",
        "act_califconvencional",
        "act_califnoconvencion",
        "act_imarecpre",
        "act_unidadconstruccion",
        "act_construccion",
        "act_terrenozhg"
        "act_terreno",
        "act_ofertasmerinm",
        "act_contactovisita",
        "act_datoslevantamiento"
    ]

    for table in tables_to_clear:
        for predio in predios_list:
            select_actpredioid=f"SELECT actpredioid from public.act_predio where actpredionumpred='{predio}';"
            
            cursor.execute(select_actpredioid)
            actpredioid=cursor.fetchone()[0]

            if actpredioid != None:
                            
                if table=="act_objetoconstruccion":
                    cursor.execute(f"""delete from act_objetoconstruccion 
                                where actgrupocalifid in (select ag.actgrupocalifid 
                                from act_unidadconstruccion au 
                                join act_califconvencional ac on au.actunidadcontruccionid =ac.actunidadcontruccionid 
                                join act_grupocalificacion ag on ac.actcalifconvencionalid =ag.actcalifconvencionalid 
                                where act_predioid = {actpredioid});""")
                
                elif table=="act_grupocalificacion":
                    cursor.execute(f"""delete from act_grupocalificacion 
                                where actcalifconvencionalid in (select ac.actcalifconvencionalid 
                                from act_unidadconstruccion au 
                                join act_califconvencional ac on au.actunidadcontruccionid =ac.actunidadcontruccionid 
                                where act_predioid = {actpredioid});""")
                    
                elif table == "act_califconvencional" or table == "act_califnoconvencion":
                    cursor.execute(f"""delete from {table} 
                                where actunidadcontruccionid in (select actunidadcontruccionid 
                                from act_unidadconstruccion where act_predioid = {actpredioid});""")
                
                elif table == "act_unidadconstruccion":
                    cursor.execute(f"""delete from act_unidadconstruccion where act_predioid={actpredioid};""")

                elif table== "act_contactovisita":
                    cursor.execute(f"""delete from act_contactovisita 
                                where actdatoslevantamientoid in (select ad.actdatoslevantamientoid from act_datoslevantamiento ad where ad.actpredioid ={actpredioid});""")
                    
                elif table== "act_terrenozhg":
                    cursor.execute(f"""delete from act_terrenozhg 
                                where actterrenoid in (select at2.actterrenoid from act_terreno at2 join act_predio ap on at2.actpredioid = ap.actpredioid where ap.actpredioid ={actpredioid});""")
                else:
                    cursor.execute(f"""delete from {table} where actpredioid={actpredioid};""")

            else:
                continue

    print("Registros asociados al reconociemiento de la manzana borrados correctamente")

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
def terrain_construction_transaction(terrain_features, construction_features, cursor, log_file):
    inserted_terrains = 0
    inserted_constructions = 0

    def get_attribute(layer, attribute_name, default):
        if attribute_name in layer["attributes"]:
            if layer["attributes"][attribute_name] is not None:
                return layer["attributes"][attribute_name]
        return default

    for terrain in terrain_features:
        npn = terrain["attributes"]["npn_"]
        actareaterreno = terrain["attributes"].get("act_area_r", 0) or 0
        actareadigitalterreno = terrain["attributes"].get("SHAPE__Area", 0) or 0
        acttipoviaid = terrain["attributes"].get("calse_via", 2) or 2
        actestadoviaid = terrain["attributes"].get("estado_vias", 1) + 1
        actinfluenciaviaid = terrain["attributes"].get("influencia_via", 1) or 1
        acttopografiaid = terrain["attributes"].get("codificacion", 1) or 1
        actdestinacionid = terrain["attributes"].get("act_destinaciones", 1) or 1
        actterrenoipmod = "0.0.0.00"
        actterrenofech = datetime.now(time_zone)
        actterrenousumod = "usuario"
        actterrenoipcre = "0.0.0.00"
        actterrenousucre = "usuario"
        
        acttienearearegistra = terrain["attributes"]["tiene_area_registral"] == 1 
        actarearegistral = terrain["attributes"].get("act_area_r", 0) or 0
        actproccatastralregistralid = 1 if terrain["attributes"]["procedimiento"] == "Actualizacion" else 8
        actobservaciones = terrain["attributes"].get("act_observ", "No registra") or "No registra"
        actfechavisitapredial = (
            datetime.fromtimestamp(terrain["attributes"]["act_fecha_"] / 1000)
            if terrain["attributes"]["act_fecha_"] is not None
            else datetime.now(time_zone)
        )
        tipoidentificacion_id = (
            int(terrain["attributes"]["tipo_documento"])
            if (
                terrain["attributes"]["tipo_documento"] is not None
                and 0 < int(terrain["attributes"]["tipo_documento"]) < 8
            )
            else 1
        )
        actnumdocreconocedor = get_attribute(terrain, "numero_documento", '')
        actprimernomreconocedor = get_attribute(terrain, "primer_nombre_reconocedor", '')
        actsegnomreconocedor = get_attribute(terrain, "segundo_nombre_reconocedor", '')
        actprimerapellrecon = get_attribute(terrain, "primer_apellido_reconocedor", '')
        actsegapellrecon = get_attribute(terrain, "segundo_apellido_reconocedor", '')
        actotroresultadovisita = get_attribute(terrain, "act_otro_r", 'No Registra')
        actdomicilionotificaciones = get_attribute(terrain, "act_domici", 'No Registra')
        actprimernombre = get_attribute(terrain, "primer_nombre", '')
        actsegundonombre = get_attribute(terrain, "segundo_nombre", '')
        actprimerapellido = get_attribute(terrain, "primer_apellido", '')
        actsegundoapellido = get_attribute(terrain, "segundo_apellido", '')
        actcorreoelectronico = get_attribute(terrain, "act_correo", '')
        actcelular = get_attribute(terrain, "act_celula", '')
        actnumerodocumento = get_attribute(terrain, "act_num_do", '')
        actsuscribeactacolin = terrain["attributes"]["suscribe_acta_de_colindancia"] == 1
        actdespojoabandono = terrain["attributes"]["suscribe_acta_de_colindancia"] == "Si"
        actresultadovisitaid = actresultadovisitaid = terrain["attributes"]["resultado_visita"]
        actestratoid = (
            terrain["attributes"]["estrato"] + 1
            if terrain["attributes"].get("estrato") is not None
            and terrain["attributes"]["estrato"] < 7
            else 7
        )
        actotroestrato = terrain["attributes"].get("otro_estrato_", 0)
        actrelacionpredioid = terrain["attributes"].get("act_relacion_predio_id",1) or 'NULL'
        actautorizanotificaciones = terrain["attributes"]["autoriza_notificaciones"] == 1
        actterrenogeo = terrain["geometry"]["rings"]
        geometry = format_to_postgis(actterrenogeo)
        
        select_act_predio = f"SELECT actpredioid, actpredionumpred FROM public.act_predio WHERE actpredionumpred = '{npn}' and actpredioestado = 'R';"
        cursor.execute(select_act_predio)
        result_predioid=cursor.fetchone()

        if result_predioid== None:
            predioid=0
        else: 
            predioid=result_predioid[0]
            cursor.execute(f"select act_sinestapr from act_sincronizacionregistros where act_predioid = {predioid} order by act_sinid desc limit 1;  ")
            result_select_estado= cursor.fetchone()

            if result_select_estado ==  None:
                select_actpredioestado = '0'

            else:
                select_actpredioestado = result_select_estado[0]

        if predioid !=0 and select_actpredioestado != 'A':

            insert_terrain = f"""
                INSERT INTO public.act_terreno (
                    actpredioid, actareaterreno, actareadigitalterreno, actavaluoterreno,
                    actmanzanaveredacod, actnumeropredial, actley56, acttipoviaid, actestadoviaid,
                    actinfluenciaviaid, acttopografiaid, actdestinacionid, actterrenoipmod,
                    actterrenofechmod, actterrenousumod, actterrenoipcre, actterrenofechcre,
                    actterrenousucre, actterrenodig, actterrenoobsrec, actterrenoestrec,
                    actterrenoobsestdig, actterrenoestdig, actterrenogeo, actterrenogeoproj
                )
                VALUES (
                    {predioid}, {actareaterreno}, {actareadigitalterreno}, 0,
                    {npn[14:17]}, '{npn}', False, {acttipoviaid}, {actestadoviaid},
                    {actinfluenciaviaid}, {acttopografiaid}, {actdestinacionid},
                    '{actterrenoipmod}', '{actterrenofech}', '{actterrenousumod}',
                    '{actterrenoipcre}', '{actterrenofech}', '{actterrenousucre}',
                    False, '{actobservaciones}', 'f', 'sin observaciones', 'f',
                    ST_Transform(ST_GeomFromText('{geometry}', 9377), 4326),
                    ST_GeomFromText('{geometry}', 9377)
                )
                RETURNING actterrenoid;
            """
            
            try:
                cursor.execute(insert_terrain)
                inserted_terrains += 1
            except Exception as e:
                print(
                    f"Error en INSERT en tabla act_terreno con la sentencia SQL: {insert_terrain}",e)
                write_log(log_file, f"Error en INSERT en tabla act_terreno con la sentencia SQL: {insert_terrain}",e)

            insert_datos_levantamiento = f"""
                INSERT INTO public.act_datoslevantamiento (
                    actpredioid, acttienearearegistra, actarearegistral, actproccatastralregistralid,
                    actobservaciones, actfechavisitapredial, tipoidentificacion_id,
                    actnumdocreconocedor, actprimernomreconocedor, actsegnomreconocedor,
                    actprimerapellrecon, actsegapellrecon, actresultadovisitaid,
                    actotroresultadovisita, actsuscribeactacolin, actdespojoabandono, actestratoid,
                    actotroestrato, act_datoslevantamientoipmod, act_datoslevantamientofechmod,
                    act_datoslevantamientousumod, act_datoslevantamientoipcre,
                    act_datoslevantamientofechcre, act_datoslevantamientousucre
                )
                VALUES (
                    {predioid}, {acttienearearegistra}, {actarearegistral}, {actproccatastralregistralid},
                    '{actobservaciones}', '{actfechavisitapredial}', {tipoidentificacion_id},
                    '{actnumdocreconocedor}', '{actprimernomreconocedor}', '{actsegnomreconocedor}',
                    '{actprimerapellrecon}', '{actsegapellrecon}', {actresultadovisitaid},
                    '{actotroresultadovisita}', {actsuscribeactacolin}, {actdespojoabandono}, {actestratoid},
                    '{actotroestrato}', '{actterrenoipmod}', '{actterrenofech}', '{actterrenousumod}',
                    '{actterrenoipcre}', '{actterrenofech}', '{actterrenousucre}'
                )
                RETURNING actdatoslevantamientoid;
            """

            try:
                cursor.execute(insert_datos_levantamiento)
                actdatoslevantamientoid = cursor.fetchone()[0]
            except Exception as e:
                print(f"Error en INSERT en tabla act_datoslevantamiento con la sentencia SQL: {insert_datos_levantamiento}", e)
                write_log(log_file, f"Error en INSERT en tabla act_datoslevantamiento con la sentencia SQL: {insert_datos_levantamiento}", e)

            insert_contacto_visita = f"""
                INSERT INTO public.act_contactovisita (
                    actautorizanotificaciones, actcorreoelectronico, actcelular,
                    actdomicilionotificaciones, actrelacionpredioid, actsegundoapellido,
                    actprimerapellido, actsegundonombre, actprimernombre, actnumerodocumento,
                    actdatoslevantamientoid, actcontactovisitaipmod, actcontactovisitafechmod,
                    actcontactovisitausumod, actcontactovisitaipcre, actcontactovisitafechcre,
                    actcontactovisitausucre, acttipoidentificacion_id
                )
                VALUES (
                    {actautorizanotificaciones}, '{actcorreoelectronico}', '{actcelular}',
                    '{actdomicilionotificaciones}', {actrelacionpredioid}, '{actsegundoapellido}',
                    '{actprimerapellido}', '{actsegundonombre}', '{actprimernombre}',
                    '{actnumerodocumento}', {actdatoslevantamientoid}, '{actterrenoipmod}',
                    '{actterrenofech}', '{actterrenousumod}', '{actterrenoipcre}',
                    '{actterrenofech}', '{actterrenousucre}', {tipoidentificacion_id}
                );
            """

            try:
                cursor.execute(insert_contacto_visita)
            except Exception as e:
                print(f"Error en INSERT en tabla act_contactovisita con la sentencia SQL: {insert_contacto_visita}", e)
                write_log(log_file, f"Error en INSERT en tabla act_contactovisita con la sentencia SQL: {insert_contacto_visita}", e)

            # this function filter constructions based on npn in terrain
            constructions_in_terrain = get_construcciones_by_npn(npn, construction_features)
            for construction in constructions_in_terrain:
                actnumeropisos = get_attribute(construction, "numero_pisos", 1)
                actnumerosotanos = get_attribute(construction, "numero_sotanos", 0)
                actnumeromezani = get_attribute(construction, "numero_mezanines", 0)
                actnumerosemisotanos = get_attribute(construction, "numero_semisotanos", 0)
                actanoconstruccion = get_attribute(construction, "act_anio_c", 0)
                actavaluoconstruccion = get_attribute(construction, "act_avaluo", 0)
                actareaplanoconstruccion = get_attribute(construction, "act_area_p", 0)
                actconaltura = get_attribute(construction, "act_altura", 0)
                actconobservaciones = get_attribute(construction, "act_observ", 'Sin observaciones')
                actareadigitalconstruccion = get_attribute(construction, "SHAPE__Area", 0) 
                act_pkconstruccion = get_attribute(construction, "pk_constru", 0)
                actconstruccionfech = datetime.now(time_zone)
                actnumeroconstruccion = get_attribute(construction, "no_construccion", 0) 
                actconstgeo = construction["geometry"]["rings"]
                geometry_construction = format_to_postgis(actconstgeo)

                insert_construccion = f"""
                    INSERT INTO public.act_construccion (
                        actpredioid, actidentificador, actnumeropisos, actnumerosotanos,
                        actnumeromezani, actnumerosemisotanos, actanoconstruccion,
                        actavaluoconstruccion, actareaplanoconstruccion,
                        actareadigitalconstruccion, actconaltura, actconobservaciones,
                        actusuacrea, actconstruccionipmod, actconstruccionfechmod,
                        actconstruccionusumod, actconstruccionipcre, actconstruccionfechcre,
                        actconstruccionusucre, act_pkconstruccion,
                        actconstruccionestdig, actconstrucciondig,
                        actconstruccionobsrec, actconstruccionestrec,
                        actconstruccionobsestdig, actconstrucciongeo,
                        actconstrucciongeoproj, actnumeroconstruccion
                    )
                    VALUES (
                        {predioid}, 'null', {actnumeropisos}, {actnumerosotanos},
                        {actnumeromezani}, {actnumerosemisotanos}, {actanoconstruccion},
                        {actavaluoconstruccion}, {actareaplanoconstruccion},
                        {actareadigitalconstruccion}, {actconaltura}, '{actconobservaciones[:99]}',
                        0 , '0.0.0.00', '{actconstruccionfech}',
                        'usuario', '0.0.0.00', '{actconstruccionfech}',
                        'usuario', {act_pkconstruccion},
                        'L', False,
                        'Sin Observaciones', 'F', 
                        'Sin Observaciones',
                        ST_Transform(ST_GeomFromText('{geometry_construction}', 9377), 4326),
                        ST_GeomFromText('{geometry_construction}', 9377),
                        {actnumeroconstruccion}
                    )
                    RETURNING act_pkconstruccion, actpredioid;
                """

                try:
                    cursor.execute(insert_construccion)
                    inserted_constructions += 1
                except Exception as e:
                    print(f"Error en INSERT en tabla act_construccion con la sentencia SQL: {insert_construccion}", e)
                    write_log(log_file, f"Error en INSERT en tabla act_construccion con la sentencia SQL: {insert_construccion}", e)

        else:
            continue

    print(f"Terrenos insertados: {inserted_terrains}")
    print(f"Construcciones insertadas :{inserted_constructions}")
    write_log(log_file, f"Terreno insertados: {inserted_terrains}")
    write_log(log_file, f"Construcciones insertadas :{inserted_constructions}")

# function to totalize scores
def totalize_score(var1, var2, var3, var4):
    variables = [var1, var2, var3, var4]
    total_sum = 0

    for var in variables:
        if var != "none" and isinstance(var, (int, float)):
            total_sum += var

    return total_sum

# function to insert units and its corresponding scores
def unit_score_transaction(unit_features, cursor, log_file):
    inserted_units = 0
    phcount = 0
    skipped_units = 0

    def get_attribute(attribute_name, default):
            return (
                unit["attributes"][attribute_name]
                if unit["attributes"][attribute_name] is not None
                else default
            )
    
    for unit in unit_features:
        pk_construction = unit["attributes"]["pk_construcciones"]
        npn_unidad = unit["attributes"]["npn_"]
        if pk_construction:
            select_pkc = f"SELECT actconstruccionid, act_pkconstruccion, actpredioid FROM public.act_construccion WHERE act_pkconstruccion = '{pk_construction}';"
            cursor.execute(select_pkc)

            contruction_was_inserted = cursor.fetchone()

            if contruction_was_inserted == None:
                construction = 0

            else: 
                construction = contruction_was_inserted[2]
                cursor.execute(f"select act_sinestapr from act_sincronizacionregistros where act_predioid = {construction} order by act_sinid desc limit 1;  ")
                result_select_estado= cursor.fetchone()

                if result_select_estado ==  None:
                    select_actpredioestado = '0'

                else:
                    select_actpredioestado = result_select_estado[0]


            if construction !=0 and select_actpredioestado !='A':
                act_predioid = contruction_was_inserted[2]

                es_ph = int(npn_unidad[21]) == 9

                if es_ph:

                    select_predio_id_ph = f"SELECT actpredioid FROM act_predio WHERE actpredionumpred = '{npn_unidad}';"

                    cursor.execute(select_predio_id_ph)
                    predio_id_existe = cursor.fetchone()

                    if predio_id_existe:
                        phcount += 1
                        act_predioid = predio_id_existe[0]
                    else:
                        print(f"Unidad en PH no encontrada en act_predio. Npn: {npn_unidad}")
                        write_log(log_file, f"Unidad en PH no encontrada en act_predio. Npn: {npn_unidad}")
                        continue


                actplantatipoid = get_attribute("act_tipo_planta", 1) + 1
                actunidadconsttipoid = get_attribute("act_tipo_unidad_construccion", 0) + 1
                acttipoconstruccionid = 2 if get_attribute("act_tipo_construccion", 0) == 1 else 1
                actgasdomiciliario = get_attribute("act_gas", 0) == 1
                acttelefono = get_attribute("act_telefono", 0) == 1
                actenergiaelectrica = get_attribute("act_energia", 0) == 1
                actalcantarillado = get_attribute("act_alcantarillado", 0) == 1
                actacueducto = get_attribute("act_acueducto", 0) == 1
                actuniconsobservaciones = get_attribute("act_observaciones", 0)
                actareaprivadaconstruida = get_attribute("SHAPE__Area", 0)
                actanioconstruccion = get_attribute("act_anio_construccion", 0)
                acttotalplantasunidad = get_attribute("act_total_plantas_unidad", 0)
                acttotallocales = get_attribute("act_total_locales", 0)
                acttotalbanos = get_attribute("act_total_banos", 0)
                acttotalhabitaciones = get_attribute("act_total_habitaciones", 0)
                acttipodominioid = 2 if unit["attributes"]["act_tipo_de_dominio"] == 1 else 1
                actaltura = get_attribute("act_altura", 0)
                actareaprivadacontruidaph = get_attribute("SHAPE__Area", 0)
                actareadigitalconstruida =  get_attribute("SHAPE__Area", 0)
                actareaconstruida =  get_attribute("SHAPE__Area", 0)
                actplantaubicacion =  get_attribute("act_planta", 0)
                actavaluounidadconstruccion =  0
                # tipo de unidad se impacta como uso y luego se actualiza.
                usoid = get_attribute("act_tipo_unidad_construccion", 0)
                actunidadcontruccionipmod = "0.0.0.00"
                actunidadcontruccionipcre = "0.0.0.00"
                actunidadcontruccionusumod = "usuario"
                actunidadcontruccionusucre = "usuario"
                actunidadcontruccionfech = datetime.now(time_zone)
                
                # # # # # # # # # # # # # # # # # # # # # # #            C A L I F I C A C I O N E S                 # # # # # # # # # # # # # # # # # # # # # # # #

                # No convencional
                anexotipo_id = get_attribute("act_tipo_anexo", None)

                if anexotipo_id is not None:
                    match anexotipo_id:
                        case 7 | 11 | 15 | 35 | 42 | 50 | 59 | 64 | 72 | 76:
                            actpuntaje = 20
                        case 3 | 6 | 10 | 14 | 21 | 25 | 28 | 31 | 34 | 38 | 41 | 45 | 49 | 55 | 58 | 62 | 68 | 71 | 75:
                            actpuntaje = 40
                        case 2 | 5 | 9 | 13 | 17 | 19 | 23 | 27 | 30 | 33 | 37 | 40 | 44 | 48 | 53 | 57 | 61 | 66 | 67 | 70 | 74:
                            actpuntaje = 60
                        case 1 | 4 | 8 | 12 | 16 | 18 | 22 | 26 | 29 | 32 | 36 | 39 | 43 | 47 | 52 | 56 | 60 | 63 | 65 | 69 | 73:
                            actpuntaje = 80
                        case 0:
                            actpuntaje = 90
                        case 51:
                            actpuntaje = 10
                        case 20 | 24 | 54:
                            actpuntaje = 50
                        case _:
                            actpuntaje = anexotipo_id
                    # add 1 to anexotipoid so it matches what we have in postgres database
                    anexotipo_id += 1

                
                # Convencional

                estructura_estadoconservacion_id = (
                    ((unit["attributes"]["estructura_grupocalif4"]) - 15)
                    if unit["attributes"]["estructura_grupocalif4"] is not None
                    else None
                )
                estructura_cubierta_id = get_attribute("estructura_grupocalif3", None) 
                estructura_muros_id = get_attribute("estructura_grupocalif2", None)
                estructura_armazon_id = get_attribute("estructura_grupocalif", None)
                estructura = [estructura_armazon_id, estructura_muros_id, estructura_cubierta_id]

                # acabados
                acabados_estadoconservacion_id = (
                    unit["attributes"].get("acabados_grupocalif3", None) - 15
                    if unit["attributes"].get("acabados_grupocalif3") is not None
                    else None
                )
                acabados_pisos_id = (
                    unit["attributes"].get("acabados_grupocalif2", None) - 4
                    if unit["attributes"].get("acabados_grupocalif2") is not None
                    else None
                )
                acabados_curbimientoMuros_id = (
                    unit["attributes"].get("acabados_grupocalif1", None) - 4
                    if unit["attributes"].get("acabados_grupocalif1") is not None
                    else None
                )
                acabados_fachada_id = (
                    unit["attributes"].get("acabados_grupocalif0", None) - 4
                    if unit["attributes"].get("acabados_grupocalif0") is not None
                    else None
                )
                acabados = [acabados_fachada_id, acabados_curbimientoMuros_id, acabados_pisos_id]

                # baños
                bano_estadoConservacion_id = (
                    unit["attributes"].get("bano_grupocalif3", None) - 15
                    if unit["attributes"].get("bano_grupocalif3") is not None
                    else None
                )
                bano_mobiliario_id = (
                    unit["attributes"].get("bano_grupocalif2", None) - 4
                    if unit["attributes"].get("bano_grupocalif2") is not None
                    else None
                )
                bano_enchapes_id = (
                    unit["attributes"].get("bano_grupocalif1", None) - 4
                    if unit["attributes"].get("bano_grupocalif1") is not None
                    else None
                )
                bano_tamaño_id = (
                    unit["attributes"].get("bano_grupocalif0", None) - 4
                    if unit["attributes"].get("bano_grupocalif0") is not None
                    else None
                )
                banos = [bano_tamaño_id, bano_enchapes_id, bano_mobiliario_id]

                # cocinas
                cocina_estadoConservacion_id = (
                    unit["attributes"].get("cocina_grupocalif3", None) - 15
                    if unit["attributes"].get("cocina_grupocalif3") is not None
                    else None
                )
                cocina_mobiliario_id = (
                    unit["attributes"].get("cocina_grupocalif2", None) - 4
                    if unit["attributes"].get("cocina_grupocalif2") is not None
                    else None
                )
                cocina_enchapes_id = (
                    unit["attributes"].get("cocina_grupocalif1", None) - 4
                    if unit["attributes"].get("cocina_grupocalif1") is not None
                    else None
                )
                cocina_tamaño_id = (
                    unit["attributes"].get("cocina_grupocalif0", None) - 4
                    if unit["attributes"].get("cocina_grupocalif0") is not None
                    else None
                )
                cocinas = [cocina_tamaño_id, cocina_enchapes_id, cocina_mobiliario_id]

                 # Usos
                usoResidencial = unit["attributes"].get("act_uso_construccin_residencial")
                usoComercial = unit["attributes"].get("act_uso_construccion_comercial")
                usoAnexo = unit["attributes"].get("act_uso_construccion_anexo")
                usoIndustrial = unit["attributes"].get("act_uso_construccion_industrial")
                usoInstitucional = unit["attributes"].get("act_uso_cons_institucional")

                actnumerounidadcons = (
                    unit["attributes"].get("no_construccion", 0)
                    if unit["attributes"].get("no_construccion") is not None
                    else 0
                )

                if usoResidencial is not None:
                    tipo = "res"
                elif usoComercial is not None or usoIndustrial is not None or usoInstitucional is not None:
                    tipo = "com"
                else:
                    tipo = "res"

                # Geometria
                actunidadgeo = unit["geometry"]["rings"]
                unit_geometry = format_to_postgis(actunidadgeo)
                actconstruccionid = contruction_was_inserted[0]

                unidadInsert = f"""
                    INSERT INTO public.act_unidadconstruccion (
                        actconstruccionid,actplantaubicacion,actareaconstruida,actareadigitalconstruida,
                        actareaprivadacontruidaph,actaltura,acttipodominioid,acttipoconstruccionid,
                        actunidadconsttipoid,actplantatipoid,acttotalhabitaciones,acttotalbanos,
                        acttotallocales,acttotalplantasunidad,actanioconstruccion,actavaluounidadconstruccion,
                        actareaprivadaconstruida,actuniconsobservaciones,actacueducto,actalcantarillado,
                        actenergiaelectrica,acttelefono,actgasdomiciliario,usoid,actunidadcontruccionipmod,
                        actunidadcontruccionusumod,actunidadcontruccionipcre,actunidadcontruccionfechcre,
                        actunidadcontruccionusucre,actunidadcontruccionfechmod,act_predioid,
                        actunidadconstruccionestrec,actunidadconstruccionestdig,actunidadconstruccionobsrec,
                        actunidadconstrucciondig, actunidadconstruccionobsestdig, actnumerounidadcons,
                        actunidadconsgeo, actunidadconsgeoproj
                    )
                    VALUES (
                        {actconstruccionid},{actplantaubicacion},{actareaconstruida},{actareadigitalconstruida},
                        {actareaprivadacontruidaph},{actaltura},{acttipodominioid},{acttipoconstruccionid},
                        {actunidadconsttipoid},{actplantatipoid},{acttotalhabitaciones},{acttotalbanos},
                        {acttotallocales},{acttotalplantasunidad},{actanioconstruccion},{actavaluounidadconstruccion},
                        {actareaprivadaconstruida},'{actuniconsobservaciones}',{actacueducto},{actalcantarillado},
                        {actenergiaelectrica},{acttelefono},{actgasdomiciliario},{usoid},'{actunidadcontruccionipmod}',
                        '{actunidadcontruccionusumod}','{actunidadcontruccionipcre}','{actunidadcontruccionfech}',
                        '{actunidadcontruccionusucre}','{actunidadcontruccionfech}', {act_predioid},
                        'L','L','Sin Observaciones',
                        False, 'Sin Observaciones',{actnumerounidadcons},
                        ST_Transform(ST_GeomFromText('{unit_geometry}', 9377), 4326),
                        ST_GeomFromText('{unit_geometry}', 9377)
                    ) RETURNING actunidadcontruccionid;
                """

                try:
                    cursor.execute(unidadInsert)
                    inserted_units += 1
                    actunidadconstruccionid = cursor.fetchone()[0]
                except Exception as e:
                    print(f"Error en INSERT en tabla act_unidadconstruccion con la sentencia SQL: {unidadInsert}", e)
                    write_log(log_file, f"Error en INSERT en tabla act_unidadconstruccion con la sentencia SQL: {unidadInsert}", e)


                def updateUsoUnidad(uso):
                    if uso is not None:
                        usoSelect = f"SELECT usoid FROM public.uso WHERE usoitfcode = {uso};"
                        cursor.execute(usoSelect)
                        uso_existe = cursor.fetchone()
                        if uso_existe:
                            try:
                                usoIdCodigo = uso_existe[0]
                                unidadUpdate = f"UPDATE public.act_unidadconstruccion SET usoid = {usoIdCodigo} WHERE actunidadcontruccionid = {actunidadconstruccionid};"
                                try:
                                    cursor.execute(unidadUpdate)
                                except Exception as e:
                                    print(f"Error en UPDATE de uso unidad en tabla act_unidadconstruccion con la sentencia SQL: {unidadUpdate}", e)
                                    write_log(log_file, f"Error en UPDATE de uso unidad en tabla act_unidadconstruccion con la sentencia SQL: {unidadUpdate}", e)
                            except Exception as e:
                                print(f"Uso no fue actualizado en act_unidadconstruccion. Actunidadconstruccionid:{actunidadconstruccionid}", e)
                                write_log(log_file, f"Uso no fue actualizado en act_unidadconstruccion. Actunidadconstruccionid:{actunidadconstruccionid}", e)

                # update de todos los usos
                if acttipoconstruccionid == 2:
                    updateUsoUnidad(usoAnexo)
                elif acttipoconstruccionid == 1:
                    if usoid == 0:
                        updateUsoUnidad(usoResidencial)
                    elif usoid == 1 or usoid == 3:
                        if usoInstitucional:
                            updateUsoUnidad(usoInstitucional)
                        elif usoComercial:
                            updateUsoUnidad(usoComercial)
                    elif usoid == 2:
                        updateUsoUnidad(usoIndustrial)

                # N O    C O N V E N C I O N A L
                if usoid == 4:

                    # CALIFICACION NO CONVERNCIONAL 
                    noConvencionalInsert = f"""
                        INSERT INTO public.act_califnoconvencion (
                            actunidadcontruccionid, anexotipo_id, actpuntaje,
                            actcalifnoconvencionaipmod, actcalifnoconvencionafechmod, actcalifnoconvencionausumod,
                            actcalifnoconvencionaipcre, actcalifnoconvencionafechcre, actcalifnoconvencionausucre
                            )
                        VALUES (
                            {actunidadconstruccionid}, {anexotipo_id}, {actpuntaje},
                            '{actavaluounidadconstruccion}', '{datetime.now(time_zone)}', '{actunidadcontruccionipmod}',
                            '{actunidadcontruccionusucre}', '{actunidadcontruccionfech}', '{actunidadcontruccionusucre}'
                            );
                    """

                    try:
                        cursor.execute(noConvencionalInsert)
                    except Exception as e:
                        print(f"Error en INSERT en tabla act_califnoconvencion con la sentencia SQL: {noConvencionalInsert}", e)
                        write_log(log_file, f"Error en INSERT en tabla act_califnoconvencion con la sentencia SQL: {noConvencionalInsert}", e)

                # C  O N V E N C I O N A L
                else: 
                    # print("convencional")
                    if usoid == 0:
                        ACT_tipo_calificacion_id = 1
                    elif usoid == 1 or usoid == 3:
                        ACT_tipo_calificacion_id = 3
                    elif usoid == 2:
                        ACT_tipo_calificacion_id = 2

                    califConvencional = f"""
                        INSERT INTO public.act_califconvencional (
                            calificartipo_id, acttotalcalificacion, actunidadcontruccionid,
                            actcalifconvencionaipmod, actcalifconvencionafechmod, actcalifconvencionausumod,
                            actcalifconvencionaipcre, actcalifconvencionafechcre, actcalifconvencionausucre
                            )
                        VALUES (
                            {ACT_tipo_calificacion_id}, 0, {actunidadconstruccionid},
                            '{actunidadcontruccionipmod}', '{datetime.now(time_zone)}', '{actunidadcontruccionusumod}',
                            '{actunidadcontruccionusucre}', '{actunidadcontruccionfech}', '{actunidadcontruccionusucre}'
                                )
                        RETURNING actcalifconvencionalid;
                    """
                    try:
                        cursor.execute(califConvencional)
                        actcalifconvencionalid = cursor.fetchone()[0]
                    except Exception as e:
                        print(f"Error en INSERT en tabla act_califconvencional con la sentencia SQL: {califConvencional}", e)
                        write_log(log_file, f"Error en INSERT en tabla act_califconvencional con la sentencia SQL: {califConvencional}", e)

                    # this function inserts on tables grupocalificacion and objeto construccion and calculates puntajes
                    def calculate_score(objects_array, code, estado_conservacion, esBanoOCocina=False):
                        if estado_conservacion is not None and estado_conservacion < 0:
                            return

                        puntajeCount = 0
                        puntajeTotalizado = 0

                        if objects_array and code and estado_conservacion:
                            grupoCalificacion = f"""
                                INSERT INTO public.act_grupocalificacion (
                                    actcalifconvencionalid, clasecaliftipo_id, estadoconservacion_id,
                                    actsubtotal, actgrupocalifipmod, actgrupocaliffechmod,
                                    actgrupocalifusumod, actgrupocalifipcre, actgrupocaliffechcre, actgrupocalifusucre
                                    )
                                VALUES (
                                    {actcalifconvencionalid}, {code}, {estado_conservacion},
                                    0, '{actunidadcontruccionipmod}', '{datetime.now(time_zone)}',
                                    '{actunidadcontruccionusumod}', '{actunidadcontruccionusucre}', '{actunidadcontruccionfech}',
                                    '{actunidadcontruccionusucre}'
                                        ) 
                                RETURNING actgrupocalifid;
                            """
                            
                            try:
                                cursor.execute(grupoCalificacion)
                                actgrupocalifid = cursor.fetchone()[0]
                            except Exception as e:
                                print(f"Error en INSERT en tabla act_grupocalificacion con la sentencia SQL: {grupoCalificacion}", e)
                                write_log(log_file, f"Error en INSERT en tabla act_grupocalificacion con la sentencia SQL: {grupoCalificacion}", e)

                            estadoConservacionPuntaje = {
                                1: 0,
                                2: 2,
                                3: 4,
                                4: 5
                            }.get(estado_conservacion, 0)

                            for object_code in objects_array:
                                if object_code:
                                    search = "residencial" if tipo == "res" else "comercial" if tipo == "com" else None

                                    if search is None:
                                        continue

                                    objetoConstruccionSearch = f"""
                                        SELECT tipoobjetoconstru_puntos, tipoobjetoconstru_id 
                                        FROM public.tipoobjetoconstru 
                                        WHERE tipoobjetoconstru_itfcode = {object_code} 
                                        AND tipoobjetoconstru_descripcion ILIKE '%{search}%';
                                    """

                                    cursor.execute(objetoConstruccionSearch)
                                    res = cursor.fetchone()
                                    tipoobjetoconstru_puntos = 0
                                    tipoobjetoconstru_id = 0

                                    if res:
                                        tipoobjetoconstru_puntos, tipoobjetoconstru_id = res

                                    puntajeCount += tipoobjetoconstru_puntos

                                    # insert in objeto construccion
                                    objetoConstruccionInsert = f"""
                                        INSERT INTO public.act_objetoconstruccion (
                                            actgrupocalifid, actppuntos, actobjetoconstruccionipmod,
                                            actobjetoconstruccionfechmod, actobjetoconstruccionusumod, actobjetoconstruccionipcre, 
                                            actobjetoconstruccionfechcre, actobjetoconstruccionusucre, tipoobjetoconstru_id
                                        )
                                        VALUES (
                                            {actgrupocalifid}, {tipoobjetoconstru_puntos}, '{actunidadcontruccionipmod}', 
                                            '{datetime.now(time_zone)}', '{actunidadcontruccionusumod}', '{actunidadcontruccionusucre}', 
                                            '{actunidadcontruccionfech}', '{actunidadcontruccionusucre}', {tipoobjetoconstru_id})
                                        RETURNING actobjetoconstruccionid;
                                    """

                                    try:
                                        cursor.execute(objetoConstruccionInsert)
                                    except Exception as e:
                                        print(
                                            f"Error en INSERT en tabla act_objetoconstruccion con la sentencia SQL: {objetoConstruccionInsert}", e
                                        )
                                        write_log(log_file, f"Error en INSERT en tabla act_objetoconstruccion con la sentencia SQL: {objetoConstruccionInsert}", e)

                                updateCalificacionSubTotal = f"""
                                    UPDATE public.act_grupocalificacion
                                    SET actsubtotal={puntajeCount}
                                    WHERE actgrupocalifid={actgrupocalifid};
                                """

                                cursor.execute(updateCalificacionSubTotal)

                                # remover estado de conservacion si el tipo es comercial y estamos calificando baños o cocinas
                                if tipo == "com" and esBanoOCocina:
                                    puntajeTotalizado = puntajeCount
                                else:
                                    puntajeTotalizado = puntajeCount + estadoConservacionPuntaje

                        return puntajeTotalizado

                    estructuraTotal = calculate_score(estructura, 1, estructura_estadoconservacion_id)
                    acabadosTotal = calculate_score(acabados, 2, acabados_estadoconservacion_id)
                    bañosTotal = calculate_score(banos, 3, bano_estadoConservacion_id, True)
                    cocinasTotal = calculate_score(cocinas, 4, cocina_estadoConservacion_id, True)

                    try:
                        totalCalificacion = totalize_score(cocinasTotal, bañosTotal, acabadosTotal, estructuraTotal)
                    
                        updateCalificacionTotal = f"""
                            UPDATE public.act_califconvencional
                            SET acttotalcalificacion={totalCalificacion}
                            WHERE actcalifconvencionalid={actcalifconvencionalid};
                        """
                        cursor.execute(updateCalificacionTotal)
                    except Exception as e:
                        print(f"Error en UPDATE de Calificación total en tabla act_califconvencional con la sentencia SQL: {updateCalificacionTotal}", e)
                        write_log(log_file, f"Error en UPDATE de Calificación total en tabla act_califconvencional con la sentencia SQL: {updateCalificacionTotal}", e)

            elif construction !=0 and select_actpredioestado =='A':
            
                continue
            
            else:
                print(f"Pk_construccion no coincide para la unidad con npn: {npn_unidad}")
                write_log(log_file, f"Pk_construccion no coincide para la unidad con npn: {npn_unidad}")
                skipped_units += 1

    print(f"Unidades insertadas: {inserted_units}")
    print(f"Unidades no insertadas (pk construccion no coincide): {skipped_units}")
    print(f"Unidades en ph insertadas: {phcount}")
    write_log(log_file, f"Unidades insertadas: {inserted_units}")
    write_log(log_file, f"Unidades no insertadas (pk construccion no coincide): {skipped_units}")
    write_log(log_file, f"Unidades en ph insertadas: {phcount}")


#Funtion to insert changes and its corresponding novelty
def act_sincronizacionregistros_transaction(cursor,change_matrix,log_file, manzana_filter, no_actualizados, actualizados):
    inserted_changes = 0
    inactivate_rows=f"""update public.act_sincronizacionregistros set act_sinregest='I' 
        where substring(act_sinregnumpre,1,17) like '{manzana_filter}%' and act_sinregest<>'I';"""
    cursor.execute(inactivate_rows)
    
    select_act_sinid= f"""select act_sinid  from public.act_sincronizacion order by act_sinid desc limit 1"""
    cursor.execute(select_act_sinid)
    act_sinid= cursor.fetchone()[0]

    select_act_sinregid = f"""select as2.act_sinregid 
            from public.act_sincronizacionregistros as2  
            order by as2.act_sinregid desc 
            limit 1;"""
    cursor.execute(select_act_sinregid)
    fetch_result = cursor.fetchone()

    if fetch_result is None:
        act_sinregid = 0
    else:
        act_sinregid = fetch_result[0]
    
    for change in change_matrix:

        act_sinregid +=1 

        if change['actpredioid']==0 or change['observacion']=='Predio existente en lo alfanumérico, pero no existe en lo geográfico':
            insert_matrix= f""" INSERT INTO public.act_sincronizacionregistros 
            (act_sinid, act_sinregid, act_sinregnumpre, act_sinregest, act_sinregestfin, act_predioid, ACT_SinRegObsSin)
            VALUES({act_sinid}, {act_sinregid}, '{change['npn']}', 'N', 'P', {change['actpredioid']}, '{change['observacion']}'); """
        
        else:
            insert_matrix= f""" INSERT INTO public.act_sincronizacionregistros 
            (act_sinid, act_sinregid, act_sinregnumpre, act_sinregest, act_sinregestfin, act_predioid, ACT_SinRegObsSin)
            VALUES({act_sinid}, {act_sinregid}, '{change['npn']}', 'S', 'S', {change['actpredioid']}, '{change['observacion']}'); """
        
        try:
            cursor.execute(insert_matrix)
            inserted_changes += 1
            
        except Exception as e:
            print(f"Error en INSERT en tabla act_sincronizacionregistros con la sentencia SQL: {insert_matrix}", e)
            write_log(log_file,f"Error en INSERT en tabla act_sincronizacionregistros con la sentencia SQL: {insert_matrix}", e)

    total=no_actualizados+actualizados

    write_log(log_file, f"Predios no sincronizados: {no_actualizados}")
    write_log(log_file, f"Predios sincronizados: {actualizados}")
    write_log(log_file, f"Total registros insertados en matriz de cambios: {total}")

    log=str(log_file)[-41:]
    
    update_act_sincronizacion=f"""update public.act_sincronizacion set act_sinfechafin =now(),act_sinactualizados ={actualizados}, 
    act_sinnoencontrados={no_actualizados} , act_sintotalregistros ={total}, 
    act_sinest ='F', act_sinarchivoerror ='{log}' 
    where public.act_sincronizacion.act_sinid = {act_sinid};"""
    cursor.execute(update_act_sincronizacion)
    
    update_procesos= f"""update public.procesos set procesos_fechafin =now(), procesos_estado ='F', procesos_ruta ='{log}' where procesos_id =21;"""
    cursor.execute(update_procesos)

    update_procesoslog=f"""update public.procesoslog set procesoslog_fechafin= now() where procesoslog_id in (
    select p.procesoslog_id 
    from public.procesoslog p 
    where procesos_id=21
    order by p.procesoslog_id desc 
    limit 1);"""
    cursor.execute(update_procesoslog)

def update_act_sincronizacion(cursor):
    update_act_sincronizacion_c=f"""update public.act_sincronizacion set act_sinest ='F'
    where public.act_sincronizacion.act_sinid in (select as2.act_sinid from act_sincronizacion as2 
        order by as2.act_sinid desc limit 1);"""
    cursor.execute(update_act_sincronizacion_c)

# logger
def create_log(manzana_filter):
    log_folder= os.getenv("log_folder")
    if not os.path.exists(log_folder):
        os.makedirs(log_folder)
    
    now = datetime.now(time_zone)
    timestamp = now.strftime("%Y-%m-%d_%H-%M-%S")
    log_file = f"{manzana_filter}_{timestamp}.txt"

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

# function to filter constructions based on npn os terrain
def get_construcciones_by_npn(npn, constructions_features):
    """the operation matches construcciones in terrenos"""

    filteredConstrucciones = [
        item for item in constructions_features if item["attributes"]["terreno_codigo"] == npn
    ]

    return filteredConstrucciones


#funtion to save change_matrix
def insert_change_matrix(terreno_features,unit_construccion_features, cursor, log_file):
    change_matrix=[]
    geographic=[]
    actualizados=0
    no_actualizados=0
    
    for feature in terreno_features:
        predio_change={}
        codigo=feature["attributes"]["codigo"]        
        cursor.execute(f"SELECT actpredioid FROM public.act_predio WHERE actpredionumpred = '{codigo}' and actpredioestado in ('R');")
        result_select_act_predio=cursor.fetchone()
        
        if result_select_act_predio ==None:
            select_act_predio=0
        else:
            select_act_predio = result_select_act_predio[0]
            cursor.execute(f"select act_sinestapr from act_sincronizacionregistros where act_predioid = {select_act_predio} order by act_sinid desc limit 1;  ")
            result_select_estado= cursor.fetchone()

            if result_select_estado ==  None:
                select_actpredioestado = '0'

            else:
                select_actpredioestado = result_select_estado[0]

        
        if select_act_predio==0:
            predio_change={'npn':codigo,'actpredioid':0, 'observacion':'Predio existente en lo geográfico, pero no existe en lo alfanumérico'}
            no_actualizados +=1

            change_matrix.append(predio_change)
            geographic.append(codigo)

        elif select_act_predio != 0 and select_actpredioestado != 'A':
            predio_change={'npn':codigo,'actpredioid':select_act_predio, 'observacion':''}
            actualizados +=1

            change_matrix.append(predio_change)
            geographic.append(codigo)
            
        else:
            continue
            
        
    for feature in unit_construccion_features:
        predio_change={}
        codigo=feature["attributes"]["npn_"]  
        cursor.execute(f"SELECT actpredioid FROM public.act_predio WHERE actpredionumpred = '{codigo}' and actpredioestado in ('R');")
        result_select_act_predio=cursor.fetchone()
        
        if result_select_act_predio ==None:
            select_act_predio=0
        else:
            select_act_predio = result_select_act_predio[0]
            cursor.execute(f"select act_sinestapr from act_sincronizacionregistros where act_predioid = {select_act_predio} order by act_sinid desc limit 1;  ")
            result_select_estado= cursor.fetchone()

            if result_select_estado ==  None:
                select_actpredioestado = '0'

            else:
                select_actpredioestado = result_select_estado[0]

        if codigo not in geographic and select_act_predio == 0:
            predio_change={'npn':codigo,'actpredioid':select_act_predio, 'observacion':'Unidad PH existente en lo geográfico, pero no existe en lo alfanumérico'}
            geographic.append(codigo)
            no_actualizados +=1
            change_matrix.append(predio_change)
            
        elif codigo not in geographic and select_act_predio != 0 and select_actpredioestado != 'A':
            predio_change={'npn':codigo,'actpredioid':select_act_predio, 'observacion':''}
            geographic.append(codigo)
            actualizados += 1
            change_matrix.append(predio_change)
            
        else:
            continue

            
    for unit in predios_list:
        predio_change={}
        cursor.execute(f"SELECT actpredioid FROM public.act_predio WHERE actpredionumpred = '{unit}' and actpredioestado = 'R';")
        fetch_result = cursor.fetchone()

        if isinstance(fetch_result, tuple):
            select_act_predio = fetch_result[0]
        elif isinstance(fetch_result, int):
            select_act_predio = fetch_result
        else:
            select_act_predio = None

        try:
            if unit not in geographic and select_act_predio != None:
                predio_change={'npn':unit,'actpredioid':select_act_predio, 'observacion':'Predio existente en lo alfanumérico, pero no existe en lo geográfico'}
                
                change_matrix.append(predio_change)
                no_actualizados += 1

            else:
                continue

        except Exception as e:
                write_log(log_file,f"Error al buscar el predio: {unit} en Multicarto", e)


    return  change_matrix, no_actualizados, actualizados

def break_sincronizacion(cursor):
    select_actsincronizacion=f"""select as2.act_sinest from act_sincronizacion as2 
        order by as2.act_sinid desc limit 1"""
    cursor.execute(select_actsincronizacion)
    estado=cursor.fetchone()[0]

    return estado


def insert_features_to_db():
    manzana_filter= predios_list[0][:17]
    
    conn = get_db_connection()
    cur = conn.cursor()

    estado=break_sincronizacion(cur)

    if estado != 'F':
        update_act_sincronizacion(cur)
    else:
        return


    # create log file
    log_file = create_log(manzana_filter)

    write_log(log_file,f"Inicio de Sincronización de la manzana {manzana_filter}")


    # clean tables from db before inserting.
    clean_tables(cur)

    
    write_log(log_file, f"Total predios Multicarto: {len(predios_list)}")


    terreno_url = os.getenv("featureTerrenoQueryUrl")
    construccion_url = os.getenv("featureConstruccionQueryUrl")
    unidad_construccion_url = os.getenv("featureUnidadConstruccionQueryUrl")

    # get features from portal layers

    terreno_features = get_features_from_portal(terreno_url, generate_token(terreno_url), [manzana_filter])

    write_log(log_file, f"Total terrenos en la GDB: {len(terreno_features)}" )
    print(f"Total terrenos en la GDB: {len(terreno_features)}")

    total_terrenos_BD = 0
    for terreno in terreno_features:
        if terreno["attributes"]["codigo"] in predios_list:
            total_terrenos_BD += 1
        else: 
            continue


    print(f"Terreno con estado realizado: {total_terrenos_BD}" )
    write_log(log_file, f"Terreno con estado realizado: {total_terrenos_BD}")

    construction_features = get_features_from_portal(
        construccion_url, generate_token(construccion_url), [manzana_filter]
    )
    print(f"Total construcciones en la GDB: {len(construction_features)}")
    write_log(log_file, f"Total construcciones en la GDB: {len(construction_features)}")

    unit_construccion_features = get_features_from_portal(
        unidad_construccion_url, generate_token(unidad_construccion_url), [manzana_filter]
    )
    print(f"Total unidades en la GDB: {len(unit_construccion_features)}")
    write_log(log_file, f"Total unidades en la GDB: {len(unit_construccion_features)}")

    terrain_construction_transaction(terreno_features, construction_features, cur, log_file)
    unit_score_transaction(unit_construccion_features, cur, log_file)

    results= insert_change_matrix(terreno_features,unit_construccion_features, cur, log_file)

    change_matrix, no_actualizados, actualizados = results 
    
    act_sincronizacionregistros_transaction(cur,change_matrix,log_file, manzana_filter, no_actualizados, actualizados)

    write_log(log_file,f"Fin de Sincronización de la manzana {manzana_filter}")

insert_features_to_db()
