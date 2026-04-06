# =====================================================
# GUARDIA PRINCIPAL (ANTI DUPLICADOS)
# =====================================================
if not record.x_studio_ticket_created:

    Partner = env['res.partner'].sudo()
    contact = False

    company_name = record.x_studio_comany_id.name or record.x_studio_company_name
    vat = record.x_studio_taxid
    contact_name = record.x_studio_contact_name

    # Normalizar email
    email = (record.x_studio_email or '').strip().lower()

    # =================================================
    # 1. CONTACTO NO EXISTE (crear o reutilizar)
    # =================================================
    if record.x_studio_contacto_no_existe:

        parent_partner = False

        # ---------------------------------------------
        # CASO A: HAY EMPRESA → buscar / crear compañía
        # ---------------------------------------------
        if company_name:
            domain = ['&',
                ('company_type', '=', 'company'),
                '|',
                ('vat', '=', vat),
                ('name', '=', company_name)
            ] if vat else ['&', ('company_type', '=', 'company'),('name', '=', company_name)]
            
            parent_partner = Partner.search(domain, limit=1)
            
            # 🛠️ OPCIONAL: Actualizar datos fiscales si el partner ya existe pero tiene campos vacíos
            if parent_partner:
                updates = {}
            
                if company_name and parent_partner.name != company_name:
                    updates['name'] = company_name
                if not parent_partner.vat and vat:
                    updates['vat'] = vat
                if record.x_studio_city:
                    updates['city'] = record.x_studio_city
                if record.x_studio_zip:
                    updates['zip'] = record.x_studio_zip
                if record.x_studio_country_id:
                    updates['country_id'] = record.x_studio_country_id.id
            
                if updates:
                    parent_partner.write(updates)

            if not parent_partner:
                parent_partner = Partner.create({
                    'name': company_name,
                    'vat': vat or False,
                    'company_type': 'company',
                    'city': record.x_studio_city or False,
                    'zip': record.x_studio_zip or False,
                    'country_id': record.x_studio_country_id.id if record.x_studio_country_id else False,
                })

        # ---------------------------------------------
        # CASO B: NO HAY EMPRESA → buscar contacto existente
        # ---------------------------------------------
        if not company_name:

            # 1️⃣ Buscar por EMAIL (prioridad máxima)
            if email:
                # 1️⃣ Intento exacto (más seguro)
                contact = Partner.search([
                    ('email', '=', email),
                    ('company_type', '=', 'person'),
                    ('active', '=', True),
                ], limit=1)
            
                # 2️⃣ Fallback con ilike (por datos históricos sucios)
                if not contact:
                    contact = Partner.search([
                        ('email', 'ilike', email),
                        ('company_type', '=', 'person'),
                        ('active', '=', True),
                    ], limit=1)

            # 2️⃣ Buscar por RFC (solo si no se encontró por email)
            if not contact and vat:
                contact = Partner.search([
                    ('vat', '=', vat),
                    ('company_type', '=', 'person'),
                    ('active', '=', True),
                ], limit=1)

            # 3️⃣ Buscar por NOMBRE (último recurso)
            if not contact and contact_name:
                contact = Partner.search([
                    ('name', '=', contact_name),
                    ('company_type', '=', 'person'),
                    ('active', '=', True),
                ], limit=1)

        # ---------------------------------------------
        # ACTUALIZAR CONTACTO EXISTENTE
        # - NO toca name
        # - RFC/VAT solo si NO está establecido
        # ---------------------------------------------
        if contact:
            update_vals = {
                'phone': record.x_studio_phone or False,
                'email': email or False,
                'function': record.x_studio_contact_position or False,
                'x_studio_is_customer': True,
                #'user_id': record.create_uid.id,
            }
        
            # 👉 Datos fiscales SOLO si no hay empresa
            if not company_name:
                update_vals.update({
                    'city': record.x_studio_city or False,
                    'zip': record.x_studio_zip or False,
                    'country_id': record.x_studio_country_id.id if record.x_studio_country_id else False,
                })
        
                # 🔐 RFC / VAT solo si el contacto no lo tiene
                if vat and not contact.vat:
                    update_vals['vat'] = vat
        
            contact.write(update_vals)

        # ---------------------------------------------
        # Crear contacto SOLO si no se encontró
        # ---------------------------------------------
        if not contact:
            contact_vals = {
                'name': contact_name,
                'phone': record.x_studio_phone or False,
                'email': email or False,
                'function': record.x_studio_contact_position or False,
                'company_type': 'person',
                'parent_id': parent_partner.id if parent_partner else False,
                'active': True,
                'x_studio_is_customer': True,
                #'user_id': record.create_uid.id,
            }

            # 👉 Si NO hay empresa, los datos fiscales van al contacto
            if not company_name:
                contact_vals.update({
                    'vat': vat or False,
                    'city': record.x_studio_city or False,
                    'zip': record.x_studio_zip or False,
                    'country_id': record.x_studio_country_id.id if record.x_studio_country_id else False,
                })

            contact = Partner.create(contact_vals)

        # Asignar contacto al ticket
        record.write({
            'x_studio_contacto': contact.id,
            'x_studio_contacto_no_existe': False,
        })

    else:
        # =================================================
        # 2. CONTACTO YA EXISTE (seleccionado por usuario)
        # =================================================
        contact = record.x_studio_contacto


    # =====================================================
    # 3. CREAR HELP DESK TICKET (SIEMPRE)
    # =====================================================
    if contact:
        env['helpdesk.ticket'].sudo().create({
            'partner_id': record.create_uid.partner_id.id,
            'x_studio_contacto_cliente': contact.id,
            'name': record.x_name,
            'description': record.x_studio_descripcin_oportunidad,
            'team_id': 13,
        })

        # =================================================
        # 4. MARCAR COMO PROCESADO
        # =================================================
        record.write({
            'x_studio_ticket_created': True,
        })
