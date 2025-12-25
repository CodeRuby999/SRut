#!/usr/bin/env python3
"""
Script de diagnóstico para investigar por qué un producto no encuentra vecinos
"""
import sqlite3
import pandas as pd
import sys
import os

# Agregar el directorio actual al path para importar funciones de app.py
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app import (
    setup_database, 
    corrige_utf8, 
    obtener_numero_puerta,
    obtener_paridad_puerta,
    son_direcciones_equivalentes,
    extract_direccion_components
)

def diagnosticar_producto(product_id_buscar):
    """Diagnostica paso a paso por qué un producto no encuentra vecinos"""
    
    print(f"\n{'='*80}")
    print(f"DIAGNÓSTICO PARA PRODUCT_ID: {product_id_buscar}")
    print(f"{'='*80}\n")
    
    config = setup_database()
    conn = sqlite3.connect(config["ruta"])
    
    try:
        # PASO 1: Verificar si el producto existe
        print("📋 PASO 1: Verificar si el producto existe en la BD")
        print("-" * 80)
        
        df_producto = pd.read_sql_query(
            f"SELECT * FROM {config['tabla']} WHERE PRODUCT_ID = ?",
            conn, params=[product_id_buscar]
        )
        df_producto = corrige_utf8(df_producto)
        
        if df_producto.empty:
            print(f"❌ ERROR: Producto {product_id_buscar} NO existe en la base de datos")
            return
        
        print(f"✅ Producto encontrado en la BD")
        producto = df_producto.iloc[0]
        
        print(f"\n📍 Información del producto:")
        print(f"   PRODUCT_ID: {producto['PRODUCT_ID']}")
        print(f"   DIRECCIÓN: {producto['DIRECCION']}")
        print(f"   DPTO: {producto['DPTO']}")
        print(f"   MUNICIPIO: {producto['MUNICIPIO']}")
        print(f"   LOCALIDAD: {producto['LOCALIDAD']}")
        print(f"   ROUTE_ID: {producto['ROUTE_ID']}")
        print(f"   SESUCICL: {producto['SESUCICL']}")
        
        # Analizar la dirección
        direccion_original = producto['DIRECCION']
        numero_puerta_original = obtener_numero_puerta(direccion_original)
        paridad_original = obtener_paridad_puerta(direccion_original)
        componentes = extract_direccion_components(direccion_original)
        
        print(f"\n🔍 Análisis de dirección:")
        print(f"   Número de puerta: {numero_puerta_original}")
        print(f"   Paridad: {paridad_original}")
        print(f"   Componentes: {componentes}")
        
        # PASO 2: Buscar productos en la misma localidad
        print(f"\n\n📋 PASO 2: Buscar productos en la misma localidad")
        print("-" * 80)
        
        query_localidad = f"""
        SELECT COUNT(*) as total
        FROM {config['tabla']} 
        WHERE DPTO = ? 
        AND MUNICIPIO = ? 
        AND LOCALIDAD = ?
        AND PRODUCT_ID != ?
        """
        
        df_count = pd.read_sql_query(
            query_localidad, conn,
            params=[producto['DPTO'], producto['MUNICIPIO'], 
                   producto['LOCALIDAD'], product_id_buscar]
        )
        
        total_localidad = df_count.iloc[0]['total']
        print(f"✅ Total productos en la misma localidad: {total_localidad}")
        
        # PASO 3: Aplicar filtro de ROUTE_ID IS NOT NULL
        print(f"\n\n📋 PASO 3: Filtrar productos con ROUTE_ID válido")
        print("-" * 80)
        
        query_route = f"""
        SELECT COUNT(*) as total
        FROM {config['tabla']} 
        WHERE DPTO = ? 
        AND MUNICIPIO = ? 
        AND LOCALIDAD = ?
        AND PRODUCT_ID != ?
        AND ROUTE_ID IS NOT NULL
        """
        
        df_count = pd.read_sql_query(
            query_route, conn,
            params=[producto['DPTO'], producto['MUNICIPIO'], 
                   producto['LOCALIDAD'], product_id_buscar]
        )
        
        total_con_route = df_count.iloc[0]['total']
        print(f"✅ Productos con ROUTE_ID válido: {total_con_route}")
        print(f"   (Filtrados: {total_localidad - total_con_route})")
        
        # PASO 4: Aplicar filtro de SESUCICL
        print(f"\n\n📋 PASO 4: Filtrar productos con SESUCICL válido (no 9000, 4000, 6000)")
        print("-" * 80)
        
        query_ciclo = f"""
        SELECT COUNT(*) as total
        FROM {config['tabla']} 
        WHERE DPTO = ? 
        AND MUNICIPIO = ? 
        AND LOCALIDAD = ?
        AND PRODUCT_ID != ?
        AND ROUTE_ID IS NOT NULL
        AND SESUCICL NOT IN (9000, 4000, 6000)
        """
        
        df_count = pd.read_sql_query(
            query_ciclo, conn,
            params=[producto['DPTO'], producto['MUNICIPIO'], 
                   producto['LOCALIDAD'], product_id_buscar]
        )
        
        total_ciclo_valido = df_count.iloc[0]['total']
        print(f"✅ Productos con ciclo válido: {total_ciclo_valido}")
        print(f"   (Filtrados: {total_con_route - total_ciclo_valido})")
        
        if total_ciclo_valido == 0:
            print(f"\n❌ NO HAY CANDIDATOS: No hay productos en la localidad con ROUTE_ID y ciclo válido")
            return
        
        # PASO 5: Cargar candidatos y filtrar por dirección equivalente
        print(f"\n\n📋 PASO 5: Filtrar por dirección equivalente (misma calle)")
        print("-" * 80)
        
        query_candidatos = f"""
        SELECT PRODUCT_ID, DIRECCION, ROUTE_ID, ROUTE_ITINERARY_ID, CONSECUTIVE, SESUCICL
        FROM {config['tabla']} 
        WHERE DPTO = ? 
        AND MUNICIPIO = ? 
        AND LOCALIDAD = ?
        AND PRODUCT_ID != ?
        AND ROUTE_ID IS NOT NULL
        AND SESUCICL NOT IN (9000, 4000, 6000)
        LIMIT 1000
        """
        
        df_candidatos = pd.read_sql_query(
            query_candidatos, conn,
            params=[producto['DPTO'], producto['MUNICIPIO'], 
                   producto['LOCALIDAD'], product_id_buscar]
        )
        df_candidatos = corrige_utf8(df_candidatos)
        
        # Filtrar por dirección equivalente
        candidatos_misma_calle = []
        for idx, row in df_candidatos.iterrows():
            if son_direcciones_equivalentes(direccion_original, row['DIRECCION']):
                candidatos_misma_calle.append(row)
        
        print(f"✅ Candidatos en la misma calle: {len(candidatos_misma_calle)}")
        print(f"   (Filtrados: {len(df_candidatos) - len(candidatos_misma_calle)})")
        
        if len(candidatos_misma_calle) == 0:
            print(f"\n❌ NO HAY CANDIDATOS: No hay productos en la misma calle")
            print(f"\n💡 Mostrando algunas direcciones cercanas (primeras 10):")
            for idx, row in df_candidatos.head(10).iterrows():
                print(f"   - {row['DIRECCION']} (PRODUCT_ID: {row['PRODUCT_ID']})")
            return
        
        # Mostrar algunos candidatos en la misma calle
        print(f"\n💡 Candidatos en la misma calle (primeros 5):")
        for candidato in candidatos_misma_calle[:5]:
            print(f"   - {candidato['DIRECCION']} (PRODUCT_ID: {candidato['PRODUCT_ID']})")
        
        # PASO 6: Filtrar por paridad
        print(f"\n\n📋 PASO 6: Filtrar por paridad ({paridad_original})")
        print("-" * 80)
        
        candidatos_misma_paridad = []
        for candidato in candidatos_misma_calle:
            paridad_candidato = obtener_paridad_puerta(candidato['DIRECCION'])
            if paridad_original and paridad_candidato == paridad_original:
                candidatos_misma_paridad.append(candidato)
            elif not paridad_original:
                candidatos_misma_paridad.append(candidato)
        
        print(f"✅ Candidatos con la misma paridad: {len(candidatos_misma_paridad)}")
        print(f"   (Filtrados: {len(candidatos_misma_calle) - len(candidatos_misma_paridad)})")
        
        if len(candidatos_misma_paridad) == 0:
            print(f"\n❌ NO HAY CANDIDATOS: Todos los vecinos están en el lado opuesto de la calle")
            print(f"\n💡 Vecinos encontrados (lado opuesto):")
            for candidato in candidatos_misma_calle[:5]:
                paridad_cand = obtener_paridad_puerta(candidato['DIRECCION'])
                numero_puerta_cand = obtener_numero_puerta(candidato['DIRECCION'])
                print(f"   - {candidato['DIRECCION']}")
                print(f"     Número: {numero_puerta_cand}, Paridad: {paridad_cand}")
            return
        
        # PASO 7: Verificar número de puerta válido
        print(f"\n\n📋 PASO 7: Verificar candidatos con número de puerta válido")
        print("-" * 80)
        
        candidatos_validos = []
        for candidato in candidatos_misma_paridad:
            numero_puerta_candidato = obtener_numero_puerta(candidato['DIRECCION'])
            if numero_puerta_original and numero_puerta_candidato:
                diferencia = abs(numero_puerta_candidato - numero_puerta_original)
                candidatos_validos.append({
                    'candidato': candidato,
                    'numero_puerta': numero_puerta_candidato,
                    'diferencia': diferencia
                })
        
        print(f"✅ Candidatos válidos (con número de puerta): {len(candidatos_validos)}")
        
        if len(candidatos_validos) == 0:
            print(f"\n❌ NO HAY CANDIDATOS VÁLIDOS: Los vecinos no tienen número de puerta extraíble")
            return
        
        # Ordenar por diferencia y mostrar los más cercanos
        candidatos_validos.sort(key=lambda x: x['diferencia'])
        
        print(f"\n✅ VECINOS ENCONTRADOS (los 5 más cercanos):")
        for i, item in enumerate(candidatos_validos[:5], 1):
            c = item['candidato']
            print(f"\n   {i}. PRODUCT_ID: {c['PRODUCT_ID']}")
            print(f"      Dirección: {c['DIRECCION']}")
            print(f"      Número puerta: {item['numero_puerta']} (diferencia: {item['diferencia']})")
            print(f"      Route: {c['ROUTE_ID']}, Itinerario: {c['ROUTE_ITINERARY_ID']}, Secuencia: {c['CONSECUTIVE']}")
        
        print(f"\n{'='*80}")
        print(f"✅ DIAGNÓSTICO COMPLETADO: Se encontraron {len(candidatos_validos)} vecinos válidos")
        print(f"{'='*80}\n")
        
    except Exception as e:
        print(f"\n❌ ERROR durante el diagnóstico: {e}")
        import traceback
        traceback.print_exc()
    finally:
        conn.close()

if __name__ == "__main__":
    if len(sys.argv) > 1:
        product_id = sys.argv[1]
    else:
        product_id = "9279052"  # Default
    
    diagnosticar_producto(product_id)

