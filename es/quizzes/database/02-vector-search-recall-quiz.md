# Cuestionario sobre recall, latencia y costo de DynamoDB Vector Search y S3 Vectors

1. ¿Cómo se construye la referencia real para recall@10?
   - A) La primera respuesta del servicio
   - B) Diez selecciones arbitrarias de personas
   - C) El 10 % del índice
   - D) Comparación por fuerza bruta de todos los vectores almacenados

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: D) Comparación por fuerza bruta de todos los vectores almacenados**

**Explicación:**
Los resultados de ANN se comparan con el resultado exhaustivo.

</details>

2. ¿Qué se observó con un filtro inline restrictivo?
   - A) Menos resultados que TopK, sin error
   - B) Una excepción
   - C) Siempre completaba TopK
   - D) Cambiaba automáticamente a la clave de partición

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: A) Menos resultados que TopK, sin error**

**Explicación:**
Comprueba tú mismo la cantidad de resultados.

</details>

3. ¿Cuál de estas afirmaciones sobre la clave de partición es verdadera?
   - A) Indexa los elementos a los que les falta la clave
   - B) No es un límite de seguridad; la aplicación debe aislar
   - C) Aísla a los inquilinos sin IAM
   - D) Busca en varias particiones a la vez

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: B) No es un límite de seguridad; la aplicación debe aislar**

**Explicación:**
La documentación lo indica.

</details>

4. ¿Qué representan las cifras de costos aquí?
   - A) Precios de AWS garantizados
   - B) Promedios del mercado
   - C) Estimaciones basadas en precios unitarios y bytes procesados
   - D) Facturas medidas

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: C) Estimaciones basadas en precios unitarios y bytes procesados**

**Explicación:**
No se comprobaron con una factura.

</details>

5. ¿Cómo se cambian las dimensiones del índice?
   - A) Se modifican con UpdateTable
   - B) Se convierten automáticamente
   - C) Se cambia la tabla a aprovisionada
   - D) Se crea un índice nuevo

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: D) Se crea un índice nuevo**

**Explicación:**
No se puede cambiar después de crearlo.

</details>

[Volver al documento](../../database/02-vector-search-recall.md)
