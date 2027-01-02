# Cuestionario sobre la verificación de TLS poscuántico en ALB y las API de AWS

1. ¿Cuál es la política predeterminada de un listener HTTPS creado mediante la CLI sin especificar ninguna?
   - A) ELBSecurityPolicy-2016-08
   - B) TLS13-1-2-Res-PQ-2025-09
   - C) TLS13-1-3-PQ
   - D) La creación falla

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: A) ELBSecurityPolicy-2016-08**

**Explicación:**
No admite TLS 1.3, así que no admite PQ.

</details>

2. Con una política PQ habilitada, ¿qué ocurre con los clientes clásicos?
   - A) Se producen errores de TLS
   - B) Se siguen conectando de forma clásica
   - C) Se rechazan todos
   - D) Se convierten en PQ

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: B) Se siguen conectando de forma clásica**

**Explicación:**
Las políticas PQ no exigen PQ (las políticas que solo admiten TLS 1.3 rechazan a los clientes TLS 1.2).

</details>

3. ¿Cómo se determina la política de ALB al destino?
   - A) De forma independiente para cada listener
   - B) La elige el cliente
   - C) Para cada balanceador de carga, según las políticas de sus listeners
   - D) Se establece para cada grupo de destino

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: C) Para cada balanceador de carga, según las políticas de sus listeners**

**Explicación:**
Cualquier listener PQ aplica la política PQ del backend.

</details>

4. ¿Por qué OpenSSL 3.5.8 de AL2023 no ofrece PQ de forma predeterminada?
   - A) La versión es demasiado antigua
   - B) ALB lo rechaza
   - C) No admite TLS 1.3
   - D) La política criptográfica del sistema no incluye ML-KEM

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: D) La política criptográfica del sistema no incluye ML-KEM**

**Explicación:**
Aplica `DEFAULT:PQ`.

</details>

5. ¿Qué demuestra correctamente que se negoció PQ?
   - A) El campo de intercambio de claves del registro de conexiones de ALB o `keyExchange` de CloudTrail
   - B) Ver TLSv1.3
   - C) El nombre del conjunto de cifrado
   - D) HTTP 200

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: A) El campo de intercambio de claves del registro de conexiones de ALB o `keyExchange` de CloudTrail**

**Explicación:**
Los nombres de los conjuntos de cifrado de TLS 1.3 no indican el intercambio de claves.

</details>

[Volver al documento](../../security/29-post-quantum-tls-alb.md)
