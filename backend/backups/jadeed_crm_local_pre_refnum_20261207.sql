--
-- PostgreSQL database dump
--

\restrict R718iv6qVNG26YLPwiU4Y6oaC6TfTbsehxBRqrzCHmNfoUa71ybrnF6l6ofK5Fe

-- Dumped from database version 17.10
-- Dumped by pg_dump version 18.4 (Homebrew)

SET statement_timeout = 0;
SET lock_timeout = 0;
SET idle_in_transaction_session_timeout = 0;
SET transaction_timeout = 0;
SET client_encoding = 'UTF8';
SET standard_conforming_strings = on;
SELECT pg_catalog.set_config('search_path', '', false);
SET check_function_bodies = false;
SET xmloption = content;
SET client_min_messages = warning;
SET row_security = off;

SET default_tablespace = '';

SET default_table_access_method = heap;

--
-- Name: api_bill; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.api_bill (
    id uuid NOT NULL,
    bill_number character varying(50) NOT NULL,
    vendor_name character varying(255) NOT NULL,
    vendor_trn character varying(50) NOT NULL,
    category character varying(30) NOT NULL,
    bill_date date NOT NULL,
    due_date date,
    description text NOT NULL,
    amount_before_vat numeric(12,2) NOT NULL,
    vat_rate numeric(5,2) NOT NULL,
    vat_amount numeric(12,2) NOT NULL,
    total_amount numeric(12,2) NOT NULL,
    status character varying(20) NOT NULL,
    attachment character varying(100),
    notes text NOT NULL,
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL,
    created_by_id bigint NOT NULL,
    goods_receipt_id uuid,
    purchase_order_id uuid,
    supplier_id uuid
);


ALTER TABLE public.api_bill OWNER TO postgres;

--
-- Name: api_billpayment; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.api_billpayment (
    id uuid NOT NULL,
    payment_number character varying(50) NOT NULL,
    payment_date date NOT NULL,
    amount numeric(12,2) NOT NULL,
    payment_method character varying(20) NOT NULL,
    reference_number character varying(100) NOT NULL,
    notes text NOT NULL,
    status character varying(20) NOT NULL,
    created_at timestamp with time zone NOT NULL,
    bill_id uuid NOT NULL,
    paid_by_id bigint NOT NULL
);


ALTER TABLE public.api_billpayment OWNER TO postgres;

--
-- Name: api_cashhandover; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.api_cashhandover (
    id uuid NOT NULL,
    handover_number character varying(50) NOT NULL,
    handover_date date NOT NULL,
    expected_cash numeric(12,2) NOT NULL,
    actual_cash numeric(12,2) NOT NULL,
    difference numeric(12,2) NOT NULL,
    notes text NOT NULL,
    status character varying(20) NOT NULL,
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL,
    received_by_id bigint,
    salesman_id bigint NOT NULL
);


ALTER TABLE public.api_cashhandover OWNER TO postgres;

--
-- Name: api_companytaxprofile; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.api_companytaxprofile (
    id uuid NOT NULL,
    company_name character varying(255) NOT NULL,
    company_address text NOT NULL,
    company_phone character varying(50) NOT NULL,
    company_email character varying(254) NOT NULL,
    company_trn character varying(50) NOT NULL,
    is_trn_verified boolean NOT NULL,
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL,
    updated_by_id bigint
);


ALTER TABLE public.api_companytaxprofile OWNER TO postgres;

--
-- Name: api_countryoforigin; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.api_countryoforigin (
    id uuid NOT NULL,
    name character varying(120) NOT NULL,
    code character varying(16) NOT NULL,
    notes text NOT NULL,
    is_active boolean NOT NULL,
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL,
    created_by_id bigint
);


ALTER TABLE public.api_countryoforigin OWNER TO postgres;

--
-- Name: api_customer; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.api_customer (
    id uuid NOT NULL,
    customer_code character varying(50) NOT NULL,
    name character varying(255) NOT NULL,
    contact_person character varying(255) NOT NULL,
    phone character varying(50) NOT NULL,
    email character varying(254) NOT NULL,
    address text NOT NULL,
    area character varying(150) NOT NULL,
    customer_type character varying(30) NOT NULL,
    credit_limit numeric(12,2) NOT NULL,
    is_active boolean NOT NULL,
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL,
    assigned_salesman_id bigint,
    trn character varying(50) NOT NULL
);


ALTER TABLE public.api_customer OWNER TO postgres;

--
-- Name: api_dailyclosing; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.api_dailyclosing (
    id uuid NOT NULL,
    closing_number character varying(50) NOT NULL,
    closing_date date NOT NULL,
    total_sales numeric(12,2) NOT NULL,
    credit_sales numeric(12,2) NOT NULL,
    cash_collected numeric(12,2) NOT NULL,
    card_collected numeric(12,2) NOT NULL,
    bank_transfer_collected numeric(12,2) NOT NULL,
    approved_cash_expenses numeric(12,2) NOT NULL,
    expected_cash numeric(12,2) NOT NULL,
    actual_cash_handed_over numeric(12,2) NOT NULL,
    cash_difference numeric(12,2) NOT NULL,
    stock_issued integer NOT NULL,
    stock_sold integer NOT NULL,
    stock_returned integer NOT NULL,
    stock_damaged integer NOT NULL,
    closing_notes text NOT NULL,
    review_notes text NOT NULL,
    status character varying(20) NOT NULL,
    submitted_at timestamp with time zone,
    reviewed_at timestamp with time zone,
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL,
    reviewed_by_id bigint,
    salesman_id bigint NOT NULL
);


ALTER TABLE public.api_dailyclosing OWNER TO postgres;

--
-- Name: api_dailyclosingstockitem; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.api_dailyclosingstockitem (
    id uuid NOT NULL,
    opening_stock integer NOT NULL,
    received_stock integer NOT NULL,
    sold_stock integer NOT NULL,
    returned_stock integer NOT NULL,
    damaged_stock integer NOT NULL,
    closing_stock integer NOT NULL,
    actual_stock integer NOT NULL,
    difference integer NOT NULL,
    created_at timestamp with time zone NOT NULL,
    daily_closing_id uuid NOT NULL,
    product_id uuid NOT NULL
);


ALTER TABLE public.api_dailyclosingstockitem OWNER TO postgres;

--
-- Name: api_damagerecord; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.api_damagerecord (
    id uuid NOT NULL,
    quantity integer NOT NULL,
    base_quantity integer NOT NULL,
    reason character varying(255) NOT NULL,
    notes text NOT NULL,
    created_at timestamp with time zone NOT NULL,
    packaging_unit_id uuid,
    product_id uuid NOT NULL,
    reported_by_id bigint NOT NULL,
    batch_id uuid,
    location_id uuid NOT NULL,
    movement_id uuid,
    CONSTRAINT api_damagerecord_base_quantity_check CHECK ((base_quantity >= 0)),
    CONSTRAINT api_damagerecord_quantity_check CHECK ((quantity >= 0))
);


ALTER TABLE public.api_damagerecord OWNER TO postgres;

--
-- Name: api_delivery; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.api_delivery (
    id uuid NOT NULL,
    delivery_number character varying(50) NOT NULL,
    delivery_date date NOT NULL,
    status character varying(20) NOT NULL,
    notes text NOT NULL,
    created_at timestamp with time zone NOT NULL,
    delivered_by_id bigint,
    salesman_id bigint NOT NULL,
    warehouse_id uuid,
    order_id uuid NOT NULL
);


ALTER TABLE public.api_delivery OWNER TO postgres;

--
-- Name: api_deliveryitem; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.api_deliveryitem (
    id uuid NOT NULL,
    quantity_delivered integer NOT NULL,
    base_quantity_delivered integer NOT NULL,
    delivery_id uuid NOT NULL,
    movement_id uuid,
    order_item_id uuid NOT NULL,
    CONSTRAINT api_deliveryitem_base_quantity_delivered_check CHECK ((base_quantity_delivered >= 0)),
    CONSTRAINT api_deliveryitem_quantity_delivered_check CHECK ((quantity_delivered >= 0))
);


ALTER TABLE public.api_deliveryitem OWNER TO postgres;

--
-- Name: api_expense; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.api_expense (
    id uuid NOT NULL,
    expense_number character varying(50) NOT NULL,
    category character varying(20) NOT NULL,
    description text NOT NULL,
    amount numeric(12,2) NOT NULL,
    payment_method character varying(20) NOT NULL,
    expense_date date NOT NULL,
    status character varying(20) NOT NULL,
    receipt_reference character varying(100) NOT NULL,
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL,
    approved_by_id bigint,
    recorded_by_id bigint NOT NULL
);


ALTER TABLE public.api_expense OWNER TO postgres;

--
-- Name: api_goodsreceiptitem; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.api_goodsreceiptitem (
    id uuid NOT NULL,
    ordered_quantity integer NOT NULL,
    previously_accepted_quantity integer NOT NULL,
    current_delivery_quantity integer NOT NULL,
    accepted_quantity integer NOT NULL,
    damaged_quantity integer NOT NULL,
    rejected_quantity integer NOT NULL,
    missing_quantity integer NOT NULL,
    base_quantity integer NOT NULL,
    batch_number character varying(100) NOT NULL,
    expiry_date date,
    notes text NOT NULL,
    rejection_reason text NOT NULL,
    packaging_unit_id uuid,
    product_id uuid NOT NULL,
    purchase_order_item_id uuid NOT NULL,
    stock_movement_id uuid,
    goods_receipt_id uuid NOT NULL,
    CONSTRAINT api_goodsreceiptitem_accepted_quantity_check CHECK ((accepted_quantity >= 0)),
    CONSTRAINT api_goodsreceiptitem_base_quantity_check CHECK ((base_quantity >= 0)),
    CONSTRAINT api_goodsreceiptitem_current_delivery_quantity_check CHECK ((current_delivery_quantity >= 0)),
    CONSTRAINT api_goodsreceiptitem_damaged_quantity_check CHECK ((damaged_quantity >= 0)),
    CONSTRAINT api_goodsreceiptitem_missing_quantity_check CHECK ((missing_quantity >= 0)),
    CONSTRAINT api_goodsreceiptitem_ordered_quantity_check CHECK ((ordered_quantity >= 0)),
    CONSTRAINT api_goodsreceiptitem_previously_accepted_quantity_check CHECK ((previously_accepted_quantity >= 0)),
    CONSTRAINT api_goodsreceiptitem_rejected_quantity_check CHECK ((rejected_quantity >= 0))
);


ALTER TABLE public.api_goodsreceiptitem OWNER TO postgres;

--
-- Name: api_goodsreceiptnote; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.api_goodsreceiptnote (
    id uuid NOT NULL,
    grn_number character varying(50) NOT NULL,
    received_date date NOT NULL,
    received_at timestamp with time zone NOT NULL,
    delivery_note_number character varying(100) NOT NULL,
    status character varying(20) NOT NULL,
    notes text NOT NULL,
    idempotency_key character varying(100),
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL,
    purchase_order_id uuid NOT NULL,
    received_by_id bigint NOT NULL,
    supplier_id uuid NOT NULL,
    warehouse_id uuid NOT NULL
);


ALTER TABLE public.api_goodsreceiptnote OWNER TO postgres;

--
-- Name: api_invoice; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.api_invoice (
    id uuid NOT NULL,
    invoice_number character varying(50) NOT NULL,
    invoice_date date NOT NULL,
    subtotal numeric(12,2) NOT NULL,
    discount_amount numeric(12,2) NOT NULL,
    taxable_amount numeric(12,2) NOT NULL,
    tax_amount numeric(12,2) NOT NULL,
    total_amount numeric(12,2) NOT NULL,
    status character varying(20) NOT NULL,
    notes text NOT NULL,
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL,
    created_by_id bigint NOT NULL,
    customer_id uuid NOT NULL,
    delivery_id uuid,
    sales_order_id uuid,
    attachment character varying(100),
    company_address text NOT NULL,
    company_email character varying(255) NOT NULL,
    company_name character varying(255) NOT NULL,
    company_phone character varying(50) NOT NULL,
    company_trn character varying(50) NOT NULL,
    customer_address text NOT NULL,
    customer_name character varying(255) NOT NULL,
    customer_phone character varying(50) NOT NULL,
    customer_trn character varying(50) NOT NULL,
    external_reference character varying(100) NOT NULL,
    idempotency_key character varying(100),
    manual_entry_reason text NOT NULL,
    source character varying(20) NOT NULL,
    stock_salesman_id bigint,
    stock_treatment character varying(30) NOT NULL,
    stock_warehouse_id uuid,
    updated_by_id bigint,
    payment_mode character varying(20) NOT NULL
);


ALTER TABLE public.api_invoice OWNER TO postgres;

--
-- Name: api_invoiceauditlog; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.api_invoiceauditlog (
    id uuid NOT NULL,
    action character varying(30) NOT NULL,
    reason text NOT NULL,
    changes jsonb NOT NULL,
    created_at timestamp with time zone NOT NULL,
    actor_id bigint NOT NULL,
    invoice_id uuid NOT NULL
);


ALTER TABLE public.api_invoiceauditlog OWNER TO postgres;

--
-- Name: api_invoiceitem; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.api_invoiceitem (
    id uuid NOT NULL,
    product_name character varying(255) NOT NULL,
    product_code character varying(50) NOT NULL,
    packaging_unit_name character varying(50) NOT NULL,
    quantity integer NOT NULL,
    base_quantity integer NOT NULL,
    unit_price numeric(10,2) NOT NULL,
    discount numeric(10,2) NOT NULL,
    taxable_amount numeric(12,2) NOT NULL,
    tax_rate numeric(5,2) NOT NULL,
    tax_amount numeric(10,2) NOT NULL,
    line_total numeric(12,2) NOT NULL,
    invoice_id uuid NOT NULL,
    packaging_unit_id uuid,
    product_id uuid,
    cost_price numeric(10,2),
    is_cost_estimated boolean NOT NULL,
    country_of_origin_id uuid,
    country_of_origin_name character varying(120) NOT NULL,
    egg_type character varying(30) NOT NULL,
    eggs_per_unit integer,
    size character varying(30) NOT NULL,
    production_batch_number character varying(100) NOT NULL,
    source_supplier_id uuid,
    source_supplier_name character varying(255) NOT NULL,
    stock_batch_id uuid,
    CONSTRAINT api_invoiceitem_base_quantity_check CHECK ((base_quantity >= 0)),
    CONSTRAINT api_invoiceitem_eggs_per_unit_check CHECK ((eggs_per_unit >= 0)),
    CONSTRAINT api_invoiceitem_quantity_check CHECK ((quantity >= 0))
);


ALTER TABLE public.api_invoiceitem OWNER TO postgres;

--
-- Name: api_originbrandproduct; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.api_originbrandproduct (
    id uuid NOT NULL,
    name character varying(255) NOT NULL,
    code character varying(50) NOT NULL,
    brand character varying(150) NOT NULL,
    description text NOT NULL,
    is_active boolean NOT NULL,
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL,
    catalog_product_id uuid,
    created_by_id bigint
);


ALTER TABLE public.api_originbrandproduct OWNER TO postgres;

--
-- Name: api_originegggrade; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.api_originegggrade (
    id uuid NOT NULL,
    name character varying(100) NOT NULL,
    code character varying(30) NOT NULL,
    description text NOT NULL,
    sort_order integer NOT NULL,
    is_active boolean NOT NULL,
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL,
    created_by_id bigint,
    CONSTRAINT api_originegggrade_sort_order_check CHECK ((sort_order >= 0))
);


ALTER TABLE public.api_originegggrade OWNER TO postgres;

--
-- Name: api_originpackagingunit; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.api_originpackagingunit (
    id uuid NOT NULL,
    name character varying(60) NOT NULL,
    eggs_per_unit integer NOT NULL,
    description character varying(255) NOT NULL,
    sort_order integer NOT NULL,
    is_active boolean NOT NULL,
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL,
    created_by_id bigint,
    CONSTRAINT api_originpackagingunit_eggs_per_unit_check CHECK ((eggs_per_unit >= 0)),
    CONSTRAINT api_originpackagingunit_sort_order_check CHECK ((sort_order >= 0))
);


ALTER TABLE public.api_originpackagingunit OWNER TO postgres;

--
-- Name: api_originstockadjustment; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.api_originstockadjustment (
    id uuid NOT NULL,
    adjustment_type character varying(20) NOT NULL,
    previous_quantity integer NOT NULL,
    new_quantity integer NOT NULL,
    delta_quantity integer NOT NULL,
    previous_display character varying(120) NOT NULL,
    new_display character varying(120) NOT NULL,
    reason text NOT NULL,
    changes_summary jsonb NOT NULL,
    created_at timestamp with time zone NOT NULL,
    adjusted_by_id bigint NOT NULL,
    receipt_id uuid NOT NULL
);


ALTER TABLE public.api_originstockadjustment OWNER TO postgres;

--
-- Name: api_originstockreceipt; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.api_originstockreceipt (
    id uuid NOT NULL,
    receipt_number character varying(50) NOT NULL,
    quantity integer NOT NULL,
    unit_label character varying(30) NOT NULL,
    eggs_per_unit integer NOT NULL,
    base_quantity integer NOT NULL,
    receipt_date date NOT NULL,
    batch_reference character varying(120) NOT NULL,
    notes text NOT NULL,
    idempotency_key character varying(100),
    created_at timestamp with time zone NOT NULL,
    country_id uuid NOT NULL,
    created_by_id bigint,
    egg_grade_id uuid,
    supplier_id uuid NOT NULL,
    adjusted_eggs integer NOT NULL,
    current_eggs_per_unit integer NOT NULL,
    current_unit_label character varying(30) NOT NULL,
    current_unit_quantity integer NOT NULL,
    expiry_date date,
    is_reversed boolean NOT NULL,
    po_invoice_reference character varying(120) NOT NULL,
    reversed_at timestamp with time zone,
    reversed_by_id bigint,
    updated_at timestamp with time zone NOT NULL,
    warehouse_id uuid,
    brand_product_id uuid,
    packaging_unit_id uuid,
    CONSTRAINT api_originstockreceipt_base_quantity_check CHECK ((base_quantity >= 0)),
    CONSTRAINT api_originstockreceipt_current_eggs_per_unit_check CHECK ((current_eggs_per_unit >= 0)),
    CONSTRAINT api_originstockreceipt_current_unit_quantity_check CHECK ((current_unit_quantity >= 0)),
    CONSTRAINT api_originstockreceipt_eggs_per_unit_check CHECK ((eggs_per_unit >= 0)),
    CONSTRAINT api_originstockreceipt_quantity_check CHECK ((quantity >= 0))
);


ALTER TABLE public.api_originstockreceipt OWNER TO postgres;

--
-- Name: api_originsupplier; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.api_originsupplier (
    id uuid NOT NULL,
    supplier_code character varying(50) NOT NULL,
    name character varying(255) NOT NULL,
    contact_person character varying(255) NOT NULL,
    phone character varying(50) NOT NULL,
    email character varying(254) NOT NULL,
    address text NOT NULL,
    notes text NOT NULL,
    is_active boolean NOT NULL,
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL,
    country_id uuid NOT NULL,
    created_by_id bigint,
    linked_supplier_id uuid
);


ALTER TABLE public.api_originsupplier OWNER TO postgres;

--
-- Name: api_packagingunit; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.api_packagingunit (
    id uuid NOT NULL,
    name character varying(30) NOT NULL,
    eggs_per_unit integer NOT NULL,
    is_active boolean NOT NULL,
    CONSTRAINT api_packagingunit_eggs_per_unit_check CHECK ((eggs_per_unit >= 0))
);


ALTER TABLE public.api_packagingunit OWNER TO postgres;

--
-- Name: api_payment; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.api_payment (
    id uuid NOT NULL,
    payment_number character varying(50) NOT NULL,
    payment_date date NOT NULL,
    amount numeric(12,2) NOT NULL,
    payment_method character varying(20) NOT NULL,
    reference_number character varying(100) NOT NULL,
    notes text NOT NULL,
    status character varying(20) NOT NULL,
    idempotency_key character varying(100),
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL,
    customer_id uuid NOT NULL,
    handover_id uuid,
    received_by_id bigint NOT NULL
);


ALTER TABLE public.api_payment OWNER TO postgres;

--
-- Name: api_paymentallocation; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.api_paymentallocation (
    id uuid NOT NULL,
    allocated_amount numeric(12,2) NOT NULL,
    created_at timestamp with time zone NOT NULL,
    invoice_id uuid NOT NULL,
    payment_id uuid NOT NULL
);


ALTER TABLE public.api_paymentallocation OWNER TO postgres;

--
-- Name: api_product; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.api_product (
    id uuid NOT NULL,
    product_code character varying(50) NOT NULL,
    name character varying(255) NOT NULL,
    egg_type character varying(20) NOT NULL,
    size character varying(20) NOT NULL,
    brand character varying(150) NOT NULL,
    description text NOT NULL,
    is_active boolean NOT NULL,
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL,
    default_packaging_unit_id uuid,
    eggs_per_pack integer,
    CONSTRAINT api_product_eggs_per_pack_check CHECK ((eggs_per_pack >= 0))
);


ALTER TABLE public.api_product OWNER TO postgres;

--
-- Name: api_productionbatch; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.api_productionbatch (
    id uuid NOT NULL,
    production_number character varying(50) NOT NULL,
    quantity_produced integer NOT NULL,
    eggs_per_pack integer NOT NULL,
    total_eggs_required integer NOT NULL,
    production_date date NOT NULL,
    expiry_date date,
    status character varying(20) NOT NULL,
    notes text NOT NULL,
    idempotency_key character varying(100),
    reversed_at timestamp with time zone,
    reversal_reason text NOT NULL,
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL,
    created_by_id bigint NOT NULL,
    packaging_unit_id uuid,
    product_id uuid NOT NULL,
    reversed_by_id bigint,
    warehouse_id uuid NOT NULL,
    CONSTRAINT api_productionbatch_eggs_per_pack_check CHECK ((eggs_per_pack >= 0)),
    CONSTRAINT api_productionbatch_quantity_produced_check CHECK ((quantity_produced >= 0)),
    CONSTRAINT api_productionbatch_total_eggs_required_check CHECK ((total_eggs_required >= 0))
);


ALTER TABLE public.api_productionbatch OWNER TO postgres;

--
-- Name: api_productionconsumption; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.api_productionconsumption (
    id uuid NOT NULL,
    raw_batch_reference character varying(120) NOT NULL,
    eggs_consumed integer NOT NULL,
    is_reversed boolean NOT NULL,
    reversed_at timestamp with time zone,
    created_at timestamp with time zone NOT NULL,
    country_of_origin_id uuid NOT NULL,
    origin_supplier_id uuid NOT NULL,
    production_batch_id uuid NOT NULL,
    source_receipt_id uuid NOT NULL,
    CONSTRAINT api_productionconsumption_eggs_consumed_check CHECK ((eggs_consumed >= 0))
);


ALTER TABLE public.api_productionconsumption OWNER TO postgres;

--
-- Name: api_productprice; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.api_productprice (
    id uuid NOT NULL,
    selling_price numeric(10,2) NOT NULL,
    purchase_price numeric(10,2),
    currency character varying(10) NOT NULL,
    effective_from date NOT NULL,
    is_active boolean NOT NULL,
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL,
    packaging_unit_id uuid NOT NULL,
    product_id uuid NOT NULL
);


ALTER TABLE public.api_productprice OWNER TO postgres;

--
-- Name: api_purchaseorder; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.api_purchaseorder (
    id uuid NOT NULL,
    po_number character varying(50) NOT NULL,
    purchase_date date NOT NULL,
    expected_delivery_date date,
    status character varying(30) NOT NULL,
    subtotal numeric(12,2) NOT NULL,
    discount numeric(12,2) NOT NULL,
    vat_rate numeric(5,2) NOT NULL,
    vat_amount numeric(12,2) NOT NULL,
    total_amount numeric(12,2) NOT NULL,
    notes text NOT NULL,
    submitted_at timestamp with time zone,
    approval_date timestamp with time zone,
    rejected_at timestamp with time zone,
    rejection_reason text NOT NULL,
    cancelled_at timestamp with time zone,
    cancellation_reason text NOT NULL,
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL,
    approved_by_id bigint,
    cancelled_by_id bigint,
    created_by_id bigint NOT NULL,
    rejected_by_id bigint,
    submitted_by_id bigint,
    supplier_id uuid NOT NULL,
    warehouse_id uuid NOT NULL
);


ALTER TABLE public.api_purchaseorder OWNER TO postgres;

--
-- Name: api_purchaseorderitem; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.api_purchaseorderitem (
    id uuid NOT NULL,
    description character varying(255) NOT NULL,
    quantity integer NOT NULL,
    base_quantity integer NOT NULL,
    unit_price numeric(10,2) NOT NULL,
    discount numeric(10,2) NOT NULL,
    vat_rate numeric(5,2) NOT NULL,
    subtotal numeric(12,2) NOT NULL,
    vat_amount numeric(10,2) NOT NULL,
    total numeric(12,2) NOT NULL,
    packaging_unit_id uuid,
    product_id uuid NOT NULL,
    purchase_order_id uuid NOT NULL,
    CONSTRAINT api_purchaseorderitem_base_quantity_check CHECK ((base_quantity >= 0)),
    CONSTRAINT api_purchaseorderitem_quantity_check CHECK ((quantity >= 0))
);


ALTER TABLE public.api_purchaseorderitem OWNER TO postgres;

--
-- Name: api_salesorder; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.api_salesorder (
    id uuid NOT NULL,
    order_number character varying(50) NOT NULL,
    sales_type character varying(20) NOT NULL,
    order_date date NOT NULL,
    status character varying(30) NOT NULL,
    subtotal numeric(12,2) NOT NULL,
    discount_amount numeric(12,2) NOT NULL,
    tax_amount numeric(12,2) NOT NULL,
    total_amount numeric(12,2) NOT NULL,
    notes text NOT NULL,
    approved_at timestamp with time zone,
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL,
    approved_by_id bigint,
    created_by_id bigint NOT NULL,
    customer_id uuid NOT NULL,
    salesman_id bigint NOT NULL,
    idempotency_key character varying(100)
);


ALTER TABLE public.api_salesorder OWNER TO postgres;

--
-- Name: api_salesorderitem; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.api_salesorderitem (
    id uuid NOT NULL,
    quantity integer NOT NULL,
    base_quantity integer NOT NULL,
    unit_price numeric(10,2) NOT NULL,
    discount numeric(10,2) NOT NULL,
    tax_rate numeric(5,2) NOT NULL,
    tax_amount numeric(10,2) NOT NULL,
    line_total numeric(12,2) NOT NULL,
    order_id uuid NOT NULL,
    packaging_unit_id uuid,
    product_id uuid NOT NULL,
    CONSTRAINT api_salesorderitem_base_quantity_check CHECK ((base_quantity >= 0)),
    CONSTRAINT api_salesorderitem_quantity_check CHECK ((quantity >= 0))
);


ALTER TABLE public.api_salesorderitem OWNER TO postgres;

--
-- Name: api_stockbatch; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.api_stockbatch (
    id uuid NOT NULL,
    batch_number character varying(100) NOT NULL,
    received_date date NOT NULL,
    expiry_date date,
    notes text NOT NULL,
    created_at timestamp with time zone NOT NULL,
    product_id uuid NOT NULL,
    warehouse_id uuid NOT NULL,
    country_of_origin_id uuid,
    eggs_per_pack integer,
    origin_supplier_id uuid,
    source_receipt_id uuid,
    production_batch_id uuid,
    CONSTRAINT api_stockbatch_eggs_per_pack_check CHECK ((eggs_per_pack >= 0))
);


ALTER TABLE public.api_stockbatch OWNER TO postgres;

--
-- Name: api_stocklocation; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.api_stocklocation (
    id uuid NOT NULL,
    name character varying(150) NOT NULL,
    location_type character varying(30) NOT NULL,
    is_active boolean NOT NULL,
    created_at timestamp with time zone NOT NULL,
    salesman_id bigint,
    warehouse_id uuid
);


ALTER TABLE public.api_stocklocation OWNER TO postgres;

--
-- Name: api_stockmovement; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.api_stockmovement (
    id uuid NOT NULL,
    movement_type character varying(20) NOT NULL,
    quantity integer NOT NULL,
    base_quantity integer NOT NULL,
    reference_number character varying(100) NOT NULL,
    notes text NOT NULL,
    created_at timestamp with time zone NOT NULL,
    batch_id uuid,
    created_by_id bigint NOT NULL,
    destination_location_id uuid,
    packaging_unit_id uuid,
    product_id uuid NOT NULL,
    source_location_id uuid,
    idempotency_key character varying(100),
    movement_date date NOT NULL,
    cancelled_at timestamp with time zone,
    cancelled_by_id bigint,
    is_reversed boolean NOT NULL,
    reversal_reason text NOT NULL,
    reversed_by_movement_id uuid,
    production_batch_id uuid,
    CONSTRAINT api_stockmovement_base_quantity_check CHECK ((base_quantity >= 0)),
    CONSTRAINT api_stockmovement_quantity_check CHECK ((quantity >= 0))
);


ALTER TABLE public.api_stockmovement OWNER TO postgres;

--
-- Name: api_stockreturnrequest; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.api_stockreturnrequest (
    id uuid NOT NULL,
    quantity integer NOT NULL,
    base_quantity integer NOT NULL,
    reason text NOT NULL,
    status character varying(20) NOT NULL,
    created_at timestamp with time zone NOT NULL,
    confirmed_at timestamp with time zone,
    batch_id uuid,
    confirmed_by_id bigint,
    created_by_id bigint NOT NULL,
    movement_id uuid,
    packaging_unit_id uuid,
    product_id uuid NOT NULL,
    salesman_id bigint NOT NULL,
    warehouse_id uuid NOT NULL,
    CONSTRAINT api_stockreturnrequest_base_quantity_check CHECK ((base_quantity >= 0)),
    CONSTRAINT api_stockreturnrequest_quantity_check CHECK ((quantity >= 0))
);


ALTER TABLE public.api_stockreturnrequest OWNER TO postgres;

--
-- Name: api_supplier; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.api_supplier (
    id uuid NOT NULL,
    supplier_code character varying(50) NOT NULL,
    name character varying(255) NOT NULL,
    contact_person character varying(255) NOT NULL,
    phone character varying(50) NOT NULL,
    email character varying(254) NOT NULL,
    address text NOT NULL,
    is_active boolean NOT NULL,
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL,
    city character varying(100) NOT NULL,
    country character varying(100) NOT NULL,
    credit_limit numeric(12,2) NOT NULL,
    opening_balance numeric(12,2) NOT NULL,
    postcode character varying(50) NOT NULL,
    state character varying(100) NOT NULL,
    supplier_type character varying(20) NOT NULL,
    trn character varying(50) NOT NULL
);


ALTER TABLE public.api_supplier OWNER TO postgres;

--
-- Name: api_user; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.api_user (
    id bigint NOT NULL,
    password character varying(128) NOT NULL,
    last_login timestamp with time zone,
    is_superuser boolean NOT NULL,
    email character varying(254) NOT NULL,
    first_name character varying(150) NOT NULL,
    last_name character varying(150) NOT NULL,
    role character varying(20) NOT NULL,
    phone_number character varying(30) NOT NULL,
    is_staff boolean NOT NULL,
    is_active boolean NOT NULL,
    date_joined timestamp with time zone NOT NULL
);


ALTER TABLE public.api_user OWNER TO postgres;

--
-- Name: api_user_groups; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.api_user_groups (
    id bigint NOT NULL,
    user_id bigint NOT NULL,
    group_id integer NOT NULL
);


ALTER TABLE public.api_user_groups OWNER TO postgres;

--
-- Name: api_user_groups_id_seq; Type: SEQUENCE; Schema: public; Owner: postgres
--

ALTER TABLE public.api_user_groups ALTER COLUMN id ADD GENERATED BY DEFAULT AS IDENTITY (
    SEQUENCE NAME public.api_user_groups_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: api_user_id_seq; Type: SEQUENCE; Schema: public; Owner: postgres
--

ALTER TABLE public.api_user ALTER COLUMN id ADD GENERATED BY DEFAULT AS IDENTITY (
    SEQUENCE NAME public.api_user_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: api_user_user_permissions; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.api_user_user_permissions (
    id bigint NOT NULL,
    user_id bigint NOT NULL,
    permission_id integer NOT NULL
);


ALTER TABLE public.api_user_user_permissions OWNER TO postgres;

--
-- Name: api_user_user_permissions_id_seq; Type: SEQUENCE; Schema: public; Owner: postgres
--

ALTER TABLE public.api_user_user_permissions ALTER COLUMN id ADD GENERATED BY DEFAULT AS IDENTITY (
    SEQUENCE NAME public.api_user_user_permissions_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: api_warehouse; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.api_warehouse (
    id uuid NOT NULL,
    name character varying(150) NOT NULL,
    location character varying(255) NOT NULL,
    is_active boolean NOT NULL,
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL
);


ALTER TABLE public.api_warehouse OWNER TO postgres;

--
-- Name: auth_group; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.auth_group (
    id integer NOT NULL,
    name character varying(150) NOT NULL
);


ALTER TABLE public.auth_group OWNER TO postgres;

--
-- Name: auth_group_id_seq; Type: SEQUENCE; Schema: public; Owner: postgres
--

ALTER TABLE public.auth_group ALTER COLUMN id ADD GENERATED BY DEFAULT AS IDENTITY (
    SEQUENCE NAME public.auth_group_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: auth_group_permissions; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.auth_group_permissions (
    id bigint NOT NULL,
    group_id integer NOT NULL,
    permission_id integer NOT NULL
);


ALTER TABLE public.auth_group_permissions OWNER TO postgres;

--
-- Name: auth_group_permissions_id_seq; Type: SEQUENCE; Schema: public; Owner: postgres
--

ALTER TABLE public.auth_group_permissions ALTER COLUMN id ADD GENERATED BY DEFAULT AS IDENTITY (
    SEQUENCE NAME public.auth_group_permissions_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: auth_permission; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.auth_permission (
    id integer NOT NULL,
    name character varying(255) NOT NULL,
    content_type_id integer NOT NULL,
    codename character varying(100) NOT NULL
);


ALTER TABLE public.auth_permission OWNER TO postgres;

--
-- Name: auth_permission_id_seq; Type: SEQUENCE; Schema: public; Owner: postgres
--

ALTER TABLE public.auth_permission ALTER COLUMN id ADD GENERATED BY DEFAULT AS IDENTITY (
    SEQUENCE NAME public.auth_permission_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: django_admin_log; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.django_admin_log (
    id integer NOT NULL,
    action_time timestamp with time zone NOT NULL,
    object_id text,
    object_repr character varying(200) NOT NULL,
    action_flag smallint NOT NULL,
    change_message text NOT NULL,
    content_type_id integer,
    user_id bigint NOT NULL,
    CONSTRAINT django_admin_log_action_flag_check CHECK ((action_flag >= 0))
);


ALTER TABLE public.django_admin_log OWNER TO postgres;

--
-- Name: django_admin_log_id_seq; Type: SEQUENCE; Schema: public; Owner: postgres
--

ALTER TABLE public.django_admin_log ALTER COLUMN id ADD GENERATED BY DEFAULT AS IDENTITY (
    SEQUENCE NAME public.django_admin_log_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: django_content_type; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.django_content_type (
    id integer NOT NULL,
    app_label character varying(100) NOT NULL,
    model character varying(100) NOT NULL
);


ALTER TABLE public.django_content_type OWNER TO postgres;

--
-- Name: django_content_type_id_seq; Type: SEQUENCE; Schema: public; Owner: postgres
--

ALTER TABLE public.django_content_type ALTER COLUMN id ADD GENERATED BY DEFAULT AS IDENTITY (
    SEQUENCE NAME public.django_content_type_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: django_migrations; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.django_migrations (
    id bigint NOT NULL,
    app character varying(255) NOT NULL,
    name character varying(255) NOT NULL,
    applied timestamp with time zone NOT NULL
);


ALTER TABLE public.django_migrations OWNER TO postgres;

--
-- Name: django_migrations_id_seq; Type: SEQUENCE; Schema: public; Owner: postgres
--

ALTER TABLE public.django_migrations ALTER COLUMN id ADD GENERATED BY DEFAULT AS IDENTITY (
    SEQUENCE NAME public.django_migrations_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: django_session; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.django_session (
    session_key character varying(40) NOT NULL,
    session_data text NOT NULL,
    expire_date timestamp with time zone NOT NULL
);


ALTER TABLE public.django_session OWNER TO postgres;

--
-- Name: token_blacklist_blacklistedtoken; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.token_blacklist_blacklistedtoken (
    id bigint NOT NULL,
    blacklisted_at timestamp with time zone NOT NULL,
    token_id bigint NOT NULL
);


ALTER TABLE public.token_blacklist_blacklistedtoken OWNER TO postgres;

--
-- Name: token_blacklist_blacklistedtoken_id_seq; Type: SEQUENCE; Schema: public; Owner: postgres
--

ALTER TABLE public.token_blacklist_blacklistedtoken ALTER COLUMN id ADD GENERATED BY DEFAULT AS IDENTITY (
    SEQUENCE NAME public.token_blacklist_blacklistedtoken_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: token_blacklist_outstandingtoken; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.token_blacklist_outstandingtoken (
    id bigint NOT NULL,
    token text NOT NULL,
    created_at timestamp with time zone,
    expires_at timestamp with time zone NOT NULL,
    user_id bigint,
    jti character varying(255) NOT NULL
);


ALTER TABLE public.token_blacklist_outstandingtoken OWNER TO postgres;

--
-- Name: token_blacklist_outstandingtoken_id_seq; Type: SEQUENCE; Schema: public; Owner: postgres
--

ALTER TABLE public.token_blacklist_outstandingtoken ALTER COLUMN id ADD GENERATED BY DEFAULT AS IDENTITY (
    SEQUENCE NAME public.token_blacklist_outstandingtoken_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Data for Name: api_bill; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.api_bill (id, bill_number, vendor_name, vendor_trn, category, bill_date, due_date, description, amount_before_vat, vat_rate, vat_amount, total_amount, status, attachment, notes, created_at, updated_at, created_by_id, goods_receipt_id, purchase_order_id, supplier_id) FROM stdin;
831d824c-adeb-4e28-809e-4af1106e4724	BIL-20261204-0001	Adnoc	499 499	FUEL	2026-12-04	\N	ful	204.81	5.00	10.24	215.05	UNPAID			2026-12-04 13:59:36.237+05:30	2026-12-04 13:59:36.237+05:30	1	\N	\N	\N
\.


--
-- Data for Name: api_billpayment; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.api_billpayment (id, payment_number, payment_date, amount, payment_method, reference_number, notes, status, created_at, bill_id, paid_by_id) FROM stdin;
\.


--
-- Data for Name: api_cashhandover; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.api_cashhandover (id, handover_number, handover_date, expected_cash, actual_cash, difference, notes, status, created_at, updated_at, received_by_id, salesman_id) FROM stdin;
\.


--
-- Data for Name: api_companytaxprofile; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.api_companytaxprofile (id, company_name, company_address, company_phone, company_email, company_trn, is_trn_verified, created_at, updated_at, updated_by_id) FROM stdin;
\.


--
-- Data for Name: api_countryoforigin; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.api_countryoforigin (id, name, code, notes, is_active, created_at, updated_at, created_by_id) FROM stdin;
75b8acba-1411-4df2-8168-3b879624b9ad	india	IN		t	2026-12-03 23:54:34.12+05:30	2026-12-03 23:54:34.12+05:30	1
\.


--
-- Data for Name: api_customer; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.api_customer (id, customer_code, name, contact_person, phone, email, address, area, customer_type, credit_limit, is_active, created_at, updated_at, assigned_salesman_id, trn) FROM stdin;
11d02c86-8f36-4660-abb1-8fabc02c4d62	96	Mihad madina	Manger	007533		Ajman	Ajman	SHOP	0.00	t	2026-11-29 09:34:03.675+05:30	2026-11-29 09:34:03.675+05:30	7	
c3d255c8-ea45-46af-9a85-5a5515b6507a	1234567123456	Al Madina	manager	123456789		dubai	deira	SUPERMARKET	0.00	t	2026-11-19 05:52:49.532+05:30	2026-11-19 05:54:20.618+05:30	5	
c7f212d0-fe45-4bf8-937e-d6b717c2ab99	98765	day to day		123456789			duabi	SUPERMARKET	0.00	t	2026-11-19 05:54:51.243+05:30	2026-11-19 05:54:51.243+05:30	5	
\.


--
-- Data for Name: api_dailyclosing; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.api_dailyclosing (id, closing_number, closing_date, total_sales, credit_sales, cash_collected, card_collected, bank_transfer_collected, approved_cash_expenses, expected_cash, actual_cash_handed_over, cash_difference, stock_issued, stock_sold, stock_returned, stock_damaged, closing_notes, review_notes, status, submitted_at, reviewed_at, created_at, updated_at, reviewed_by_id, salesman_id) FROM stdin;
\.


--
-- Data for Name: api_dailyclosingstockitem; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.api_dailyclosingstockitem (id, opening_stock, received_stock, sold_stock, returned_stock, damaged_stock, closing_stock, actual_stock, difference, created_at, daily_closing_id, product_id) FROM stdin;
\.


--
-- Data for Name: api_damagerecord; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.api_damagerecord (id, quantity, base_quantity, reason, notes, created_at, packaging_unit_id, product_id, reported_by_id, batch_id, location_id, movement_id) FROM stdin;
\.


--
-- Data for Name: api_delivery; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.api_delivery (id, delivery_number, delivery_date, status, notes, created_at, delivered_by_id, salesman_id, warehouse_id, order_id) FROM stdin;
1276efe0-d113-490b-874a-f5e934a70031	DEL-20261203-0001	2026-12-03	DELIVERED	Instant Direct Sale: SO-20261203-0001	2026-12-04 00:57:50.199+05:30	7	7	\N	5ca2ccc4-e5be-4b38-9561-f3f7e6c557a4
3583cd0a-a4dc-42bf-ba52-8bdd20622330	DEL-20261119-0002	2026-11-19	DELIVERED	Instant Direct Sale: SO-20261119-0003	2026-11-19 10:17:46.568+05:30	5	5	\N	663dce85-5c4d-4b4d-b6c6-c802cd9ba043
561813aa-b462-49d6-beab-3f6594cb9996	DEL-20261119-0001	2026-11-19	DELIVERED	Instant Direct Sale: SO-20261119-0001	2026-11-19 07:01:06.516+05:30	5	5	\N	d45b46c8-bb8b-4969-b970-5aebc92c6fe0
fd070bca-0f14-4561-b74e-dcfcc37b7b27	DEL-20261203-0002	2026-12-03	DELIVERED	Instant Direct Sale: SO-20261203-0002	2026-12-04 01:02:45.755+05:30	7	7	\N	3f0a5065-3c05-4869-ade8-4f2dcd4135f7
ef6163c2-1a6e-4e86-97a7-17f349d24b02	DEL-20261207-0001	2026-12-07	DELIVERED	Warehouse delivery dispatch	2026-12-07 01:46:51.794017+05:30	1	5	e8746873-7d4a-455a-8eab-0c3fa0119e3c	fcfc1422-39fd-4ccb-97c2-1ae10fd34f4b
95cce5c6-0ada-4eb8-998e-0f00bde1c697	DEL-20261207-0002	2026-12-07	DELIVERED	Instant Direct Sale: SO-20261207-0001	2026-12-07 02:20:13.400009+05:30	7	7	\N	75744151-b8b6-4ae6-85a6-b814905d7721
\.


--
-- Data for Name: api_deliveryitem; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.api_deliveryitem (id, quantity_delivered, base_quantity_delivered, delivery_id, movement_id, order_item_id) FROM stdin;
1c709d7b-b350-42b0-9d07-fc4392fc8f28	21	21	3583cd0a-a4dc-42bf-ba52-8bdd20622330	f3d6b3fa-a760-4c3a-aaeb-0324ea1abc30	2a9d05dc-98f8-4e39-ae9f-a22609814f5e
4bf00b9f-1242-47b9-bb9e-1d91eee18813	1	1	561813aa-b462-49d6-beab-3f6594cb9996	f5b79130-14d6-4cdd-baec-efa1be638021	9eb22c57-7a5b-42a7-8567-52ee9118b171
9c625eb8-5c1f-4741-ab0d-1165d85530da	1	30	fd070bca-0f14-4561-b74e-dcfcc37b7b27	49053f20-37e2-460e-a804-8cab2372840c	c72f7895-0cf9-452d-97e6-b624337f51b2
e3cffc2a-4b78-42ee-9dd4-2bb3dbc4ba96	2	60	1276efe0-d113-490b-874a-f5e934a70031	37f0895f-20e4-4cc2-95ed-e939d3fe0dde	26c83ee6-615f-4bbe-9cd0-0c0bfceede24
27ddf4df-b000-46e2-bb3e-3ab8777b9c5b	1	1	ef6163c2-1a6e-4e86-97a7-17f349d24b02	4d8205a6-87b2-4ad7-99bb-5e00f2f084f6	3f353e96-1654-404f-937a-4d74bdb979d6
56da88d6-52aa-497f-aa06-eea050e21b63	11	11	95cce5c6-0ada-4eb8-998e-0f00bde1c697	f1cc85cb-8edf-47df-b703-3ed91a6ad442	f0a0167c-5001-496c-b700-ea0617576b91
\.


--
-- Data for Name: api_expense; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.api_expense (id, expense_number, category, description, amount, payment_method, expense_date, status, receipt_reference, created_at, updated_at, approved_by_id, recorded_by_id) FROM stdin;
\.


--
-- Data for Name: api_goodsreceiptitem; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.api_goodsreceiptitem (id, ordered_quantity, previously_accepted_quantity, current_delivery_quantity, accepted_quantity, damaged_quantity, rejected_quantity, missing_quantity, base_quantity, batch_number, expiry_date, notes, rejection_reason, packaging_unit_id, product_id, purchase_order_item_id, stock_movement_id, goods_receipt_id) FROM stdin;
\.


--
-- Data for Name: api_goodsreceiptnote; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.api_goodsreceiptnote (id, grn_number, received_date, received_at, delivery_note_number, status, notes, idempotency_key, created_at, updated_at, purchase_order_id, received_by_id, supplier_id, warehouse_id) FROM stdin;
\.


--
-- Data for Name: api_invoice; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.api_invoice (id, invoice_number, invoice_date, subtotal, discount_amount, taxable_amount, tax_amount, total_amount, status, notes, created_at, updated_at, created_by_id, customer_id, delivery_id, sales_order_id, attachment, company_address, company_email, company_name, company_phone, company_trn, customer_address, customer_name, customer_phone, customer_trn, external_reference, idempotency_key, manual_entry_reason, source, stock_salesman_id, stock_treatment, stock_warehouse_id, updated_by_id, payment_mode) FROM stdin;
28f26317-c6a3-4ddf-a5f0-5244a094e812	INV-20261203-0002	2026-12-03	10.00	0.00	10.00	0.50	10.50	ISSUED		2026-12-04 01:02:45.758+05:30	2026-12-04 01:02:45.758+05:30	7	11d02c86-8f36-4660-abb1-8fabc02c4d62	fd070bca-0f14-4561-b74e-dcfcc37b7b27	3f0a5065-3c05-4869-ade8-4f2dcd4135f7												\N		AUTOMATIC	\N	NOT_APPLICABLE	\N	\N	CREDIT
88cfc77f-609f-46bb-8c00-c13aeedfed89	INV-20261119-0002	2026-11-19	420.00	0.00	420.00	21.00	441.00	ISSUED		2026-11-19 10:17:46.571+05:30	2026-11-19 10:17:46.571+05:30	5	c3d255c8-ea45-46af-9a85-5a5515b6507a	3583cd0a-a4dc-42bf-ba52-8bdd20622330	663dce85-5c4d-4b4d-b6c6-c802cd9ba043												\N		AUTOMATIC	\N	NOT_APPLICABLE	\N	\N	CREDIT
b1637f96-73c7-4c62-a073-c625e9d289d5	10056789098765432345	2026-12-04	9.72	0.00	9.72	0.49	10.21	ISSUED		2026-12-04 14:05:49.499+05:30	2026-12-04 14:05:49.499+05:30	1	c3d255c8-ea45-46af-9a85-5a5515b6507a	\N	\N		Al Aweer Fruit & Vegetable Market Zone C, Dubai, UAE	sales@jadeedaljazeera.ae	Jadeed Al Jazeera Egg Trading LLC	+971 4 333 4567	100234567800003	deira, dubai	Al Madina	123456789			36ce60f8-4119-47c3-b47a-5f96a81e8254	eoor	MANUAL	7	DEDUCT_NOW	\N	1	CREDIT
fec4079e-086a-47ae-b992-cc803ddac5e6	INV-20261119-0001	2026-11-19	10.00	0.00	10.00	0.50	10.50	ISSUED		2026-11-19 07:01:06.519+05:30	2026-11-19 07:01:06.519+05:30	5	c3d255c8-ea45-46af-9a85-5a5515b6507a	561813aa-b462-49d6-beab-3f6594cb9996	d45b46c8-bb8b-4969-b970-5aebc92c6fe0												\N		AUTOMATIC	\N	NOT_APPLICABLE	\N	\N	CREDIT
1f8ba4b8-8606-47f4-83cc-bd34bb8f1799	INV-20261207-0001	2026-12-07	11.00	0.00	11.00	0.55	11.55	ISSUED		2026-12-07 01:46:51.929894+05:30	2026-12-07 01:46:51.929911+05:30	1	c3d255c8-ea45-46af-9a85-5a5515b6507a	ef6163c2-1a6e-4e86-97a7-17f349d24b02	fcfc1422-39fd-4ccb-97c2-1ae10fd34f4b		Al Aweer Fruit & Vegetable Market Zone C, Dubai, UAE	sales@jadeedaljazeera.ae	Jadeed Al Jazeera Egg Trading LLC	+971 4 333 4567	100234567800003	deira, dubai	Al Madina	123456789			\N		AUTOMATIC	\N	NOT_APPLICABLE	\N	\N	CREDIT
b001fe1c-59c9-4ab9-8078-e858672916de	INV-20261203-0001	2026-12-03	20.00	0.00	20.00	1.00	21.00	ISSUED		2026-12-04 00:57:50.201+05:30	2026-12-07 02:06:45.718498+05:30	7	11d02c86-8f36-4660-abb1-8fabc02c4d62	1276efe0-d113-490b-874a-f5e934a70031	5ca2ccc4-e5be-4b38-9561-f3f7e6c557a4												\N		AUTOMATIC	\N	NOT_APPLICABLE	\N	\N	CREDIT
c52bd247-8464-47e2-9c0d-1e31d221bdc8	INV-20261207-0002	2026-12-07	110.00	0.00	110.00	5.50	115.50	ISSUED		2026-12-07 02:20:13.407243+05:30	2026-12-07 02:20:13.407254+05:30	7	11d02c86-8f36-4660-abb1-8fabc02c4d62	95cce5c6-0ada-4eb8-998e-0f00bde1c697	75744151-b8b6-4ae6-85a6-b814905d7721		Al Aweer Fruit & Vegetable Market Zone C, Dubai, UAE	sales@jadeedaljazeera.ae	Jadeed Al Jazeera Egg Trading LLC	+971 4 333 4567	100234567800003	Ajman, Ajman	Mihad madina	007533			DSINV-eec297fd-65ed-4099-8f7e-68d39b779a25		AUTOMATIC	\N	NOT_APPLICABLE	\N	\N	CREDIT
\.


--
-- Data for Name: api_invoiceauditlog; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.api_invoiceauditlog (id, action, reason, changes, created_at, actor_id, invoice_id) FROM stdin;
8e9d1e53-32b8-4035-a591-9b6911a54b9f	CREATED	eoor	{"source": "MANUAL", "invoice_date": "2026-12-04", "payment_mode": "CREDIT", "total_amount": "10.21", "invoice_number": "10056789098765432345", "payment_number": null, "stock_treatment": "DEDUCT_NOW"}	2026-12-04 14:05:49.524+05:30	1	b1637f96-73c7-4c62-a073-c625e9d289d5
be60ce0a-d177-4cc9-9de6-d676ae626f21	CREATED	Automatic tax invoice generated from delivery DEL-20261207-0001.	{"source": "AUTOMATIC", "payment_mode": "CREDIT", "payment_number": null, "delivery_number": "DEL-20261207-0001"}	2026-12-07 01:46:51.989034+05:30	1	1f8ba4b8-8606-47f4-83cc-bd34bb8f1799
c0c20509-94c8-4579-ad6e-0443322f12c4	CREATED	Automatic tax invoice generated from direct van sale SO-20261207-0001.	{"source": "AUTOMATIC", "order_number": "SO-20261207-0001", "payment_mode": "CREDIT", "payment_number": null}	2026-12-07 02:20:13.431847+05:30	7	c52bd247-8464-47e2-9c0d-1e31d221bdc8
\.


--
-- Data for Name: api_invoiceitem; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.api_invoiceitem (id, product_name, product_code, packaging_unit_name, quantity, base_quantity, unit_price, discount, taxable_amount, tax_rate, tax_amount, line_total, invoice_id, packaging_unit_id, product_id, cost_price, is_cost_estimated, country_of_origin_id, country_of_origin_name, egg_type, eggs_per_unit, size, production_batch_number, source_supplier_id, source_supplier_name, stock_batch_id) FROM stdin;
135bb972-dafb-48cd-91fc-8603cd50454e	Al Ain Jazeera 15×24	AAJ-15X24	Piece	1	1	9.72	0.00	9.72	5.00	0.49	10.21	b1637f96-73c7-4c62-a073-c625e9d289d5	4f143fed-0d7b-4cae-967a-7eaa608b1b17	2448aea3-cec2-4270-a932-e249f409a1b1	\N	t	\N		White Eggs	1	Medium		\N		\N
9f4754e1-1681-4432-bf1b-fd47406ad879	Al Ain Jazeera 15×24	AAJ-15X24	Pieces	1	1	10.00	0.00	10.00	5.00	0.50	10.50	fec4079e-086a-47ae-b992-cc803ddac5e6	\N	2448aea3-cec2-4270-a932-e249f409a1b1	\N	t	\N			\N			\N		\N
b97a1a1a-e4d3-4b23-9b5c-6ba3bcbce048	Al Ain Jazeera 15×24	AAJ-15X24	Tray	2	60	10.00	0.00	20.00	5.00	1.00	21.00	b001fe1c-59c9-4ab9-8078-e858672916de	e674f360-28c8-4794-a04b-e60936a049c4	2448aea3-cec2-4270-a932-e249f409a1b1	\N	t	\N			\N			\N		\N
de0236c1-370a-41f4-a172-1251b61f0312	Al Ain Jazeera 15×24	AAJ-15X24	Tray	1	30	10.00	0.00	10.00	5.00	0.50	10.50	28f26317-c6a3-4ddf-a5f0-5244a094e812	e674f360-28c8-4794-a04b-e60936a049c4	2448aea3-cec2-4270-a932-e249f409a1b1	\N	t	\N			\N			\N		\N
e02c84ac-2fd4-49cf-81b4-51211e9177f4	Al Ain Jazeera 15×24	AAJ-15X24	Pieces	21	21	20.00	0.00	420.00	5.00	21.00	441.00	88cfc77f-609f-46bb-8c00-c13aeedfed89	\N	2448aea3-cec2-4270-a932-e249f409a1b1	\N	t	\N			\N			\N		\N
b45717fe-aa31-4d9d-8fc3-313969ef484d	Jadeed 15×24	JAD-15X24	Piece	1	1	11.00	0.00	11.00	5.00	0.55	11.55	1f8ba4b8-8606-47f4-83cc-bd34bb8f1799	4f143fed-0d7b-4cae-967a-7eaa608b1b17	3b663caf-9523-47c6-9d97-87aa306bf8e6	\N	t	75b8acba-1411-4df2-8168-3b879624b9ad	india	White Eggs	1	Medium	PRD-20261201-0001	483104b6-0d97-450a-a6ba-6554e053c565	sehz`	3866b417-1eee-4e80-b3e5-d8689dc7da98
842d211e-76c7-4384-b55a-59da5534f1c9	Al Ain Jazeera 15×24	AAJ-15X24	Piece	11	11	10.00	0.00	110.00	5.00	5.50	115.50	c52bd247-8464-47e2-9c0d-1e31d221bdc8	4f143fed-0d7b-4cae-967a-7eaa608b1b17	2448aea3-cec2-4270-a932-e249f409a1b1	\N	t	\N		White Eggs	1	Medium		\N		\N
\.


--
-- Data for Name: api_originbrandproduct; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.api_originbrandproduct (id, name, code, brand, description, is_active, created_at, updated_at, catalog_product_id, created_by_id) FROM stdin;
3289a2d6-9f29-4719-9298-3168c242360a	Zahr Al Khaleej 15×24	ZAK-15X24	Zahr Al Khaleej	Zahr Al Khaleej fresh table eggs, packed in 15 retail packs of 24 eggs (360 eggs per carton).	t	2026-12-04 00:21:26.166+05:30	2026-12-04 00:21:26.166+05:30	c2a333ff-45e7-4c72-8094-83ee2494d541	\N
40396670-62a8-4768-9e08-55c1b5b3a4cd	Quil 18×24	QUL-18X24	Quil	Quil specialty eggs, packed in 18 retail boxes of 24 eggs (432 eggs per carton).	t	2026-12-04 00:21:26.162+05:30	2026-12-04 00:21:26.162+05:30	12cb2509-ea68-4ea5-8b8b-ec89ae1ea185	\N
721542ea-43c8-4ac2-94ac-77325159c0e0	Super Six 6×60	SS-6X60	Super Six	Super Six large commercial table eggs, packed in 6 flats of 60 eggs (360 eggs per carton).	t	2026-12-04 00:21:26.164+05:30	2026-12-04 00:21:26.164+05:30	a08ad41d-26ac-46a6-a76f-b6e4c7eabc23	\N
72d9cbfc-6e84-44e7-9118-b87008ef32f8	Jadeed 15×24	JAD-15X24	Jadeed	Jadeed premium fresh table eggs, packed in 15 packs of 24 eggs (360 eggs per carton).	t	2026-12-04 00:21:26.144+05:30	2026-12-04 00:21:26.144+05:30	3b663caf-9523-47c6-9d97-87aa306bf8e6	\N
776ae175-7920-45fb-bad9-e0c8d30f34e1	Al Ain Jazeera 15×24	AAJ-15X24	Al Ain Jazeera	Al Ain Jazeera fresh white table eggs, packed in 15 retail packs of 24 eggs (360 eggs per carton).	t	2026-12-04 00:21:26.071+05:30	2026-12-04 00:21:26.071+05:30	2448aea3-cec2-4270-a932-e249f409a1b1	\N
7e443f8f-4989-4f41-a74e-5f7ad581b2b9	Extra Large 15×24	XL-15X24	Extra Large	Extra Large premium graded fresh table eggs, 15 packs of 24 eggs (360 eggs per carton).	t	2026-12-04 00:21:26.123+05:30	2026-12-04 00:21:26.123+05:30	e8818c54-e112-41d0-88de-d388721a3578	\N
983af3dd-84b3-4888-b437-046f88349fa8	Al Ain Jazeera 6×60	AAJ-6X60	Al Ain Jazeera	Al Ain Jazeera fresh white table eggs, packed in 6 boxes of 60 eggs (360 eggs per carton).	t	2026-12-04 00:21:26.1+05:30	2026-12-04 00:21:26.1+05:30	8bf009cc-841a-41e0-b2f5-ba0911081ce7	\N
abae3c38-a5c6-4320-9777-2fd89e8998f7	Jadeed 30×12	JAD-30X12	Jadeed	Jadeed premium fresh table eggs, packed in 30 dozen boxes of 12 eggs (360 eggs per carton).	t	2026-12-04 00:21:26.147+05:30	2026-12-04 00:21:26.147+05:30	5576add6-a6ed-4b60-96e3-565502c8e5e0	\N
bbaa51cb-4347-450c-a6b5-63d92105513e	Manhar 30×12	MNH-30X12	Manhar	Manhar fresh farm eggs, packed in 30 dozen boxes of 12 eggs (360 eggs per carton).	t	2026-12-04 00:21:26.16+05:30	2026-12-04 00:21:26.16+05:30	ea0408a2-7c02-48b3-a037-76440d8d3815	\N
d26b0a81-7151-4c5b-92db-da1efb62a438	Jadeed 6×6	JAD-6X6	Jadeed	Jadeed premium fresh eggs, compact retail pack of 6 boxes of 6 eggs (36 eggs total).	t	2026-12-04 00:21:26.151+05:30	2026-12-04 00:21:26.151+05:30	bb1c3831-73a7-4269-b30d-71757824f8e3	\N
dbdd694f-1925-4080-aed1-a30ef8282566	Al Ain Jazeera 30×12	AAJ-30X12	Al Ain Jazeera	Al Ain Jazeera fresh white table eggs, packed in 30 dozen packs of 12 eggs (360 eggs per carton).	t	2026-12-04 00:21:26.098+05:30	2026-12-04 00:21:26.098+05:30	86716156-0220-4636-9030-d3dc996a0b07	\N
e44a7cf0-52c6-4910-8291-691fba1f86f1	Zahr Al Khaleej 6×60	ZAK-6X60	Zahr Al Khaleej	Zahr Al Khaleej fresh table eggs, packed in 6 trays of 60 eggs (360 eggs per carton).	t	2026-12-04 00:21:26.177+05:30	2026-12-04 00:21:26.177+05:30	92498649-f06c-46ea-91a7-91b99cabf24c	\N
fa6d7c8e-b5e1-4440-9915-eba44d643108	Zahr Al Khaleej 30×12	ZAK-30X12	Zahr Al Khaleej	Zahr Al Khaleej fresh table eggs, packed in 30 dozen cartons of 12 eggs (360 eggs per carton).	t	2026-12-04 00:21:26.17+05:30	2026-12-04 00:21:26.17+05:30	6d34f9d0-fa01-4bba-b79b-4c0c0007158e	\N
\.


--
-- Data for Name: api_originegggrade; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.api_originegggrade (id, name, code, description, sort_order, is_active, created_at, updated_at, created_by_id) FROM stdin;
6f846338-de11-49a0-a101-bfaa099a9ccf	l			1	t	2026-12-04 00:36:36.853+05:30	2026-12-04 00:36:36.853+05:30	1
\.


--
-- Data for Name: api_originpackagingunit; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.api_originpackagingunit (id, name, eggs_per_unit, description, sort_order, is_active, created_at, updated_at, created_by_id) FROM stdin;
7250312f-084c-4382-9977-1afc9b5e80a1	PIECE	1	Individual Egg (1 egg)	1	t	2026-12-05 00:04:29.132315+05:30	2026-12-05 00:04:29.132327+05:30	\N
0a44e20a-9605-40ac-b1ca-b85383383d9f	BOX	12	Box (12 eggs)	2	t	2026-12-05 00:04:29.134897+05:30	2026-12-05 00:04:29.134909+05:30	\N
8fee19e0-9c2c-4f76-b32e-1aef60f0280d	TRAY	30	Tray (30 eggs)	3	t	2026-12-05 00:04:29.136498+05:30	2026-12-05 00:04:29.136509+05:30	\N
51ab69bb-95af-43da-9a5f-55c9656d5af9	CARTON	360	Carton (360 eggs)	4	t	2026-12-05 00:04:29.138084+05:30	2026-12-05 00:04:29.138094+05:30	\N
\.


--
-- Data for Name: api_originstockadjustment; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.api_originstockadjustment (id, adjustment_type, previous_quantity, new_quantity, delta_quantity, previous_display, new_display, reason, changes_summary, created_at, adjusted_by_id, receipt_id) FROM stdin;
\.


--
-- Data for Name: api_originstockreceipt; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.api_originstockreceipt (id, receipt_number, quantity, unit_label, eggs_per_unit, base_quantity, receipt_date, batch_reference, notes, idempotency_key, created_at, country_id, created_by_id, egg_grade_id, supplier_id, adjusted_eggs, current_eggs_per_unit, current_unit_label, current_unit_quantity, expiry_date, is_reversed, po_invoice_reference, reversed_at, reversed_by_id, updated_at, warehouse_id, brand_product_id, packaging_unit_id) FROM stdin;
a4bcdb8c-2847-4e79-8d57-afa1d2db4999	OREC-00001	1	TRAY	30	30	2026-12-03	567		a09cc617-fb4f-413c-8ce5-bc481de0ac64	2026-12-04 00:36:47.901+05:30	75b8acba-1411-4df2-8168-3b879624b9ad	1	6f846338-de11-49a0-a101-bfaa099a9ccf	483104b6-0d97-450a-a6ba-6554e053c565	0	30	TRAY	1	\N	f		\N	\N	2026-12-04 00:36:47.901+05:30	e8746873-7d4a-455a-8eab-0c3fa0119e3c	776ae175-7920-45fb-bad9-e0c8d30f34e1	8fee19e0-9c2c-4f76-b32e-1aef60f0280d
0b02c287-cdde-43d5-9529-c7db62141a30	OREC-00002	1	CARTON	360	360	2026-12-06	1	n	bef186d4-7853-4647-8f8c-c033867a7fd4	2026-12-06 20:06:37.455294+05:30	75b8acba-1411-4df2-8168-3b879624b9ad	1	\N	483104b6-0d97-450a-a6ba-6554e053c565	0	360	CARTON	1	2026-12-30	f		\N	\N	2026-12-06 20:06:37.455307+05:30	e8746873-7d4a-455a-8eab-0c3fa0119e3c	\N	51ab69bb-95af-43da-9a5f-55c9656d5af9
\.


--
-- Data for Name: api_originsupplier; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.api_originsupplier (id, supplier_code, name, contact_person, phone, email, address, notes, is_active, created_at, updated_at, country_id, created_by_id, linked_supplier_id) FROM stdin;
483104b6-0d97-450a-a6ba-6554e053c565	OSUP-0001	sehz`						t	2026-12-04 00:36:26.545+05:30	2026-12-04 00:36:26.545+05:30	75b8acba-1411-4df2-8168-3b879624b9ad	1	\N
\.


--
-- Data for Name: api_packagingunit; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.api_packagingunit (id, name, eggs_per_unit, is_active) FROM stdin;
4f143fed-0d7b-4cae-967a-7eaa608b1b17	PIECE	1	t
68e626a1-8554-4211-b9f7-0c37a3e3abcd	CARTON	360	t
6bf342e8-e1fd-46e0-9fe7-6bf02cad41dd	BOX	12	t
e674f360-28c8-4794-a04b-e60936a049c4	TRAY	30	t
\.


--
-- Data for Name: api_payment; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.api_payment (id, payment_number, payment_date, amount, payment_method, reference_number, notes, status, idempotency_key, created_at, updated_at, customer_id, handover_id, received_by_id) FROM stdin;
dba72bf1-c94d-4407-9095-b5a82c51258a	PAY-20261207-0001	2026-12-06	10.00	CASH		[REVERSED on 2026-12-06 20:36 by Hamad Al Nuaimi: Payment reversed upon customer dispute / return verification.]	REVERSED	PAY-UI-1796589133502-90cutg	2026-12-07 02:02:24.608195+05:30	2026-12-07 02:06:45.694754+05:30	11d02c86-8f36-4660-abb1-8fabc02c4d62	\N	1
\.


--
-- Data for Name: api_paymentallocation; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.api_paymentallocation (id, allocated_amount, created_at, invoice_id, payment_id) FROM stdin;
\.


--
-- Data for Name: api_product; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.api_product (id, product_code, name, egg_type, size, brand, description, is_active, created_at, updated_at, default_packaging_unit_id, eggs_per_pack) FROM stdin;
12cb2509-ea68-4ea5-8b8b-ec89ae1ea185	QUL-18X24	Quil 18×24	OTHER	SMALL	Quil	Quil specialty eggs, packed in 18 retail boxes of 24 eggs (432 eggs per carton).	t	2026-11-19 05:51:33.841+05:30	2026-11-19 05:51:33.841+05:30	\N	\N
2448aea3-cec2-4270-a932-e249f409a1b1	AAJ-15X24	Al Ain Jazeera 15×24	WHITE	MEDIUM	Al Ain Jazeera	Al Ain Jazeera fresh white table eggs, packed in 15 retail packs of 24 eggs (360 eggs per carton).	t	2026-11-19 05:51:33.822+05:30	2026-11-19 05:51:33.822+05:30	\N	\N
3b663caf-9523-47c6-9d97-87aa306bf8e6	JAD-15X24	Jadeed 15×24	WHITE	MEDIUM	Jadeed	Jadeed premium fresh table eggs, packed in 15 packs of 24 eggs (360 eggs per carton).	t	2026-11-19 05:51:33.832+05:30	2026-11-19 05:51:33.832+05:30	\N	\N
5576add6-a6ed-4b60-96e3-565502c8e5e0	JAD-30X12	Jadeed 30×12	WHITE	MEDIUM	Jadeed	Jadeed premium fresh table eggs, packed in 30 dozen boxes of 12 eggs (360 eggs per carton).	t	2026-11-19 05:51:33.834+05:30	2026-11-19 05:51:33.834+05:30	\N	\N
6d34f9d0-fa01-4bba-b79b-4c0c0007158e	ZAK-30X12	Zahr Al Khaleej 30×12	WHITE	MEDIUM	Zahr Al Khaleej	Zahr Al Khaleej fresh table eggs, packed in 30 dozen cartons of 12 eggs (360 eggs per carton).	t	2026-11-19 05:51:33.844+05:30	2026-11-19 05:51:33.844+05:30	\N	\N
86716156-0220-4636-9030-d3dc996a0b07	AAJ-30X12	Al Ain Jazeera 30×12	WHITE	MEDIUM	Al Ain Jazeera	Al Ain Jazeera fresh white table eggs, packed in 30 dozen packs of 12 eggs (360 eggs per carton).	t	2026-11-19 05:51:33.826+05:30	2026-11-19 05:51:33.826+05:30	\N	\N
8bf009cc-841a-41e0-b2f5-ba0911081ce7	AAJ-6X60	Al Ain Jazeera 6×60	WHITE	MEDIUM	Al Ain Jazeera	Al Ain Jazeera fresh white table eggs, packed in 6 boxes of 60 eggs (360 eggs per carton).	t	2026-11-19 05:51:33.817+05:30	2026-11-19 05:51:33.817+05:30	\N	\N
92498649-f06c-46ea-91a7-91b99cabf24c	ZAK-6X60	Zahr Al Khaleej 6×60	WHITE	MEDIUM	Zahr Al Khaleej	Zahr Al Khaleej fresh table eggs, packed in 6 trays of 60 eggs (360 eggs per carton).	t	2026-11-19 05:51:33.849+05:30	2026-11-19 05:51:33.849+05:30	\N	\N
a08ad41d-26ac-46a6-a76f-b6e4c7eabc23	SS-6X60	Super Six 6×60	WHITE	LARGE	Super Six	Super Six large commercial table eggs, packed in 6 flats of 60 eggs (360 eggs per carton).	t	2026-11-19 05:51:33.836+05:30	2026-11-19 05:51:33.836+05:30	\N	\N
bb1c3831-73a7-4269-b30d-71757824f8e3	JAD-6X6	Jadeed 6×6	WHITE	MEDIUM	Jadeed	Jadeed premium fresh eggs, compact retail pack of 6 boxes of 6 eggs (36 eggs total).	t	2026-11-19 05:51:33.83+05:30	2026-11-19 05:51:33.83+05:30	\N	\N
c2a333ff-45e7-4c72-8094-83ee2494d541	ZAK-15X24	Zahr Al Khaleej 15×24	WHITE	MEDIUM	Zahr Al Khaleej	Zahr Al Khaleej fresh table eggs, packed in 15 retail packs of 24 eggs (360 eggs per carton).	t	2026-11-19 05:51:33.847+05:30	2026-11-19 05:51:33.847+05:30	\N	\N
e8818c54-e112-41d0-88de-d388721a3578	XL-15X24	Extra Large 15×24	WHITE	EXTRA_LARGE	Extra Large	Extra Large premium graded fresh table eggs, 15 packs of 24 eggs (360 eggs per carton).	t	2026-11-19 05:51:33.838+05:30	2026-11-19 05:51:33.838+05:30	\N	\N
ea0408a2-7c02-48b3-a037-76440d8d3815	MNH-30X12	Manhar 30×12	WHITE	MEDIUM	Manhar	Manhar fresh farm eggs, packed in 30 dozen boxes of 12 eggs (360 eggs per carton).	t	2026-11-19 05:51:33.84+05:30	2026-11-19 05:51:33.84+05:30	\N	\N
\.


--
-- Data for Name: api_productionbatch; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.api_productionbatch (id, production_number, quantity_produced, eggs_per_pack, total_eggs_required, production_date, expiry_date, status, notes, idempotency_key, reversed_at, reversal_reason, created_at, updated_at, created_by_id, packaging_unit_id, product_id, reversed_by_id, warehouse_id) FROM stdin;
37f824ff-32b7-40dc-ad27-e6c39b22e710	PRD-20261205-0001	1	30	30	2026-12-05	2026-12-31	COMPLETED		ba300408-5836-4c46-b5fa-b8651766fb38	\N		2026-12-05 20:06:42.573187+05:30	2026-12-05 20:06:42.573255+05:30	1	\N	86716156-0220-4636-9030-d3dc996a0b07	\N	e8746873-7d4a-455a-8eab-0c3fa0119e3c
a0d6c6f5-94a2-4419-9ba3-a661c9271aeb	PRD-20261201-0001	24	15	360	2026-12-01	2026-12-14	COMPLETED		683ebc62-c984-4ea6-b086-47a84e7e7574	\N		2026-12-06 20:10:09.247247+05:30	2026-12-06 20:10:09.247261+05:30	1	\N	3b663caf-9523-47c6-9d97-87aa306bf8e6	\N	e8746873-7d4a-455a-8eab-0c3fa0119e3c
\.


--
-- Data for Name: api_productionconsumption; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.api_productionconsumption (id, raw_batch_reference, eggs_consumed, is_reversed, reversed_at, created_at, country_of_origin_id, origin_supplier_id, production_batch_id, source_receipt_id) FROM stdin;
7ee0d4a8-9a6f-415b-8a04-b0ca460e0f94	567	30	f	\N	2026-12-05 20:06:42.58151+05:30	75b8acba-1411-4df2-8168-3b879624b9ad	483104b6-0d97-450a-a6ba-6554e053c565	37f824ff-32b7-40dc-ad27-e6c39b22e710	a4bcdb8c-2847-4e79-8d57-afa1d2db4999
6f0e8c31-241d-4338-90b4-27fbd0d3c8a0	1	360	f	\N	2026-12-06 20:10:09.25315+05:30	75b8acba-1411-4df2-8168-3b879624b9ad	483104b6-0d97-450a-a6ba-6554e053c565	a0d6c6f5-94a2-4419-9ba3-a661c9271aeb	0b02c287-cdde-43d5-9529-c7db62141a30
\.


--
-- Data for Name: api_productprice; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.api_productprice (id, selling_price, purchase_price, currency, effective_from, is_active, created_at, updated_at, packaging_unit_id, product_id) FROM stdin;
\.


--
-- Data for Name: api_purchaseorder; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.api_purchaseorder (id, po_number, purchase_date, expected_delivery_date, status, subtotal, discount, vat_rate, vat_amount, total_amount, notes, submitted_at, approval_date, rejected_at, rejection_reason, cancelled_at, cancellation_reason, created_at, updated_at, approved_by_id, cancelled_by_id, created_by_id, rejected_by_id, submitted_by_id, supplier_id, warehouse_id) FROM stdin;
\.


--
-- Data for Name: api_purchaseorderitem; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.api_purchaseorderitem (id, description, quantity, base_quantity, unit_price, discount, vat_rate, subtotal, vat_amount, total, packaging_unit_id, product_id, purchase_order_id) FROM stdin;
\.


--
-- Data for Name: api_salesorder; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.api_salesorder (id, order_number, sales_type, order_date, status, subtotal, discount_amount, tax_amount, total_amount, notes, approved_at, created_at, updated_at, approved_by_id, created_by_id, customer_id, salesman_id, idempotency_key) FROM stdin;
3f0a5065-3c05-4869-ade8-4f2dcd4135f7	SO-20261203-0002	DIRECT_SALE	2026-12-03	DELIVERED	10.00	0.00	0.50	10.50		2026-12-04 01:02:45.749+05:30	2026-12-04 01:02:45.75+05:30	2026-12-04 01:02:45.75+05:30	7	7	11d02c86-8f36-4660-abb1-8fabc02c4d62	7	8b8f4bc1-ef7d-40b7-b720-b9ddc023ba76
5ca2ccc4-e5be-4b38-9561-f3f7e6c557a4	SO-20261203-0001	DIRECT_SALE	2026-12-03	DELIVERED	20.00	0.00	1.00	21.00		2026-12-04 00:57:50.196+05:30	2026-12-04 00:57:50.197+05:30	2026-12-04 00:57:50.197+05:30	7	7	11d02c86-8f36-4660-abb1-8fabc02c4d62	7	40675b1f-f5db-4c31-8ade-8c6b10a0d5ee
663dce85-5c4d-4b4d-b6c6-c802cd9ba043	SO-20261119-0003	DIRECT_SALE	2026-11-19	DELIVERED	420.00	0.00	21.00	441.00		2026-11-19 10:17:46.565+05:30	2026-11-19 10:17:46.565+05:30	2026-11-19 10:17:46.565+05:30	5	5	c3d255c8-ea45-46af-9a85-5a5515b6507a	5	\N
d45b46c8-bb8b-4969-b970-5aebc92c6fe0	SO-20261119-0001	DIRECT_SALE	2026-11-19	DELIVERED	10.00	0.00	0.50	10.50		2026-11-19 07:01:06.509+05:30	2026-11-19 07:01:06.511+05:30	2026-11-19 07:01:06.511+05:30	5	5	c3d255c8-ea45-46af-9a85-5a5515b6507a	5	\N
fcfc1422-39fd-4ccb-97c2-1ae10fd34f4b	SO-20261119-0002	ORDER_BASED	2026-11-19	DELIVERED	11.00	0.00	0.55	11.55		2026-11-19 10:17:15.547+05:30	2026-11-19 10:16:18.563+05:30	2026-12-07 01:46:51.895475+05:30	1	5	c3d255c8-ea45-46af-9a85-5a5515b6507a	5	\N
75744151-b8b6-4ae6-85a6-b814905d7721	SO-20261207-0001	DIRECT_SALE	2026-12-07	DELIVERED	110.00	0.00	5.50	115.50		2026-12-07 02:20:13.388658+05:30	2026-12-07 02:20:13.38915+05:30	2026-12-07 02:20:13.389159+05:30	7	7	11d02c86-8f36-4660-abb1-8fabc02c4d62	7	eec297fd-65ed-4099-8f7e-68d39b779a25
\.


--
-- Data for Name: api_salesorderitem; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.api_salesorderitem (id, quantity, base_quantity, unit_price, discount, tax_rate, tax_amount, line_total, order_id, packaging_unit_id, product_id) FROM stdin;
26c83ee6-615f-4bbe-9cd0-0c0bfceede24	2	60	10.00	0.00	5.00	1.00	21.00	5ca2ccc4-e5be-4b38-9561-f3f7e6c557a4	e674f360-28c8-4794-a04b-e60936a049c4	2448aea3-cec2-4270-a932-e249f409a1b1
2a9d05dc-98f8-4e39-ae9f-a22609814f5e	21	21	20.00	0.00	5.00	21.00	441.00	663dce85-5c4d-4b4d-b6c6-c802cd9ba043	\N	2448aea3-cec2-4270-a932-e249f409a1b1
3f353e96-1654-404f-937a-4d74bdb979d6	1	1	11.00	0.00	5.00	0.55	11.55	fcfc1422-39fd-4ccb-97c2-1ae10fd34f4b	4f143fed-0d7b-4cae-967a-7eaa608b1b17	3b663caf-9523-47c6-9d97-87aa306bf8e6
9eb22c57-7a5b-42a7-8567-52ee9118b171	1	1	10.00	0.00	5.00	0.50	10.50	d45b46c8-bb8b-4969-b970-5aebc92c6fe0	\N	2448aea3-cec2-4270-a932-e249f409a1b1
c72f7895-0cf9-452d-97e6-b624337f51b2	1	30	10.00	0.00	5.00	0.50	10.50	3f0a5065-3c05-4869-ade8-4f2dcd4135f7	e674f360-28c8-4794-a04b-e60936a049c4	2448aea3-cec2-4270-a932-e249f409a1b1
f0a0167c-5001-496c-b700-ea0617576b91	11	11	10.00	0.00	5.00	5.50	115.50	75744151-b8b6-4ae6-85a6-b814905d7721	4f143fed-0d7b-4cae-967a-7eaa608b1b17	2448aea3-cec2-4270-a932-e249f409a1b1
\.


--
-- Data for Name: api_stockbatch; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.api_stockbatch (id, batch_number, received_date, expiry_date, notes, created_at, product_id, warehouse_id, country_of_origin_id, eggs_per_pack, origin_supplier_id, source_receipt_id, production_batch_id) FROM stdin;
1a14d1ef-77a9-40f9-ba60-5dc55f638dca	BATCH-261119-2292	2026-11-19	2026-12-10		2026-11-19 06:52:54.286+05:30	2448aea3-cec2-4270-a932-e249f409a1b1	e8746873-7d4a-455a-8eab-0c3fa0119e3c	\N	\N	\N	\N	\N
a045ea2c-ea0b-428e-bf62-24b81485e32b	PRD-20261205-0001	2026-12-05	2026-12-31	Produced in PRD-20261205-0001 from sehz` (india) raw batch 567	2026-12-05 20:06:42.590745+05:30	86716156-0220-4636-9030-d3dc996a0b07	e8746873-7d4a-455a-8eab-0c3fa0119e3c	75b8acba-1411-4df2-8168-3b879624b9ad	30	483104b6-0d97-450a-a6ba-6554e053c565	a4bcdb8c-2847-4e79-8d57-afa1d2db4999	37f824ff-32b7-40dc-ad27-e6c39b22e710
3866b417-1eee-4e80-b3e5-d8689dc7da98	PRD-20261201-0001	2026-12-01	2026-12-14	Produced in PRD-20261201-0001 from sehz` (india) raw batch 1	2026-12-06 20:10:09.262187+05:30	3b663caf-9523-47c6-9d97-87aa306bf8e6	e8746873-7d4a-455a-8eab-0c3fa0119e3c	75b8acba-1411-4df2-8168-3b879624b9ad	15	483104b6-0d97-450a-a6ba-6554e053c565	0b02c287-cdde-43d5-9529-c7db62141a30	a0d6c6f5-94a2-4419-9ba3-a661c9271aeb
\.


--
-- Data for Name: api_stocklocation; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.api_stocklocation (id, name, location_type, is_active, created_at, salesman_id, warehouse_id) FROM stdin;
12941a3a-e2ca-4fe6-b98f-8c9f4b2a9410	Warehouse: Jadeed al jazeera	WAREHOUSE	t	2026-11-19 06:33:05.292+05:30	\N	e8746873-7d4a-455a-8eab-0c3fa0119e3c
2a71b41f-6981-4b9c-bf7c-0170497693fd	Customer: Al Madina	CUSTOMER	t	2026-11-19 07:01:06.498+05:30	\N	\N
2d91bcd9-a35f-402b-b817-cff7ae15e816	Van: Mihad Bornio	SALESMAN	t	2026-11-29 09:12:09.122+05:30	7	\N
785addbf-6c36-4d89-9932-7a43753f95e9	Van: ahmad noufal	SALESMAN	t	2026-11-19 05:55:34.692+05:30	5	\N
79b0827e-ea12-4f96-8869-fcf3385ede30	External Suppliers / Adjustments	EXTERNAL	t	2026-11-19 06:52:54.292+05:30	\N	\N
a5afce01-5685-44d1-aeb7-6dfc6b55c010	Customer: Mihad madina	CUSTOMER	t	2026-12-04 00:57:50.192+05:30	\N	\N
b5f2d73c-906e-47fe-9a64-50263e59407e	Damaged / Quarantine Stock	DAMAGED	t	2026-11-19 04:58:40.732+05:30	\N	\N
16846d5c-373b-4a7a-bc80-253dde0372b7	Van: Hamad Al Nuaimi	SALESMAN	t	2026-12-06 20:19:02.034302+05:30	1	\N
\.


--
-- Data for Name: api_stockmovement; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.api_stockmovement (id, movement_type, quantity, base_quantity, reference_number, notes, created_at, batch_id, created_by_id, destination_location_id, packaging_unit_id, product_id, source_location_id, idempotency_key, movement_date, cancelled_at, cancelled_by_id, is_reversed, reversal_reason, reversed_by_movement_id, production_batch_id) FROM stdin;
1983ecf1-5699-4620-8df4-1b125c00f60f	SALE	1	1	MINV-10056789098765432345	Manual Invoice 10056789098765432345 (eoor)	2026-12-04 14:05:49.516+05:30	\N	1	2a71b41f-6981-4b9c-bf7c-0170497693fd	4f143fed-0d7b-4cae-967a-7eaa608b1b17	2448aea3-cec2-4270-a932-e249f409a1b1	2d91bcd9-a35f-402b-b817-cff7ae15e816	\N	2026-12-04	\N	\N	f		\N	\N
37f0895f-20e4-4cc2-95ed-e939d3fe0dde	SALE	2	60	DIR-SO-20261203-0001	Direct Sale to Mihad madina	2026-12-04 00:57:50.203+05:30	\N	7	a5afce01-5685-44d1-aeb7-6dfc6b55c010	e674f360-28c8-4794-a04b-e60936a049c4	2448aea3-cec2-4270-a932-e249f409a1b1	2d91bcd9-a35f-402b-b817-cff7ae15e816	\N	2026-12-03	\N	\N	f		\N	\N
49053f20-37e2-460e-a804-8cab2372840c	SALE	1	30	DIR-SO-20261203-0002	Direct Sale to Mihad madina	2026-12-04 01:02:45.761+05:30	\N	7	a5afce01-5685-44d1-aeb7-6dfc6b55c010	e674f360-28c8-4794-a04b-e60936a049c4	2448aea3-cec2-4270-a932-e249f409a1b1	2d91bcd9-a35f-402b-b817-cff7ae15e816	\N	2026-12-03	\N	\N	f		\N	\N
9e968313-5b48-4083-8f3a-9c7bc4f27cfd	TRANSFER	10	300	DISPATCH-261203		2026-12-04 00:56:18.958+05:30	\N	1	2d91bcd9-a35f-402b-b817-cff7ae15e816	e674f360-28c8-4794-a04b-e60936a049c4	2448aea3-cec2-4270-a932-e249f409a1b1	12941a3a-e2ca-4fe6-b98f-8c9f4b2a9410	3da68de3-0b5e-439e-9bd5-cce8db8128d2	2026-12-03	\N	\N	f		\N	\N
db7b0c3b-1564-4f82-9cde-25740ddc3912	TRANSFER	10	3600	TRF-261119-688	morning	2026-11-19 06:53:17.384+05:30	\N	3	785addbf-6c36-4d89-9932-7a43753f95e9	68e626a1-8554-4211-b9f7-0c37a3e3abcd	2448aea3-cec2-4270-a932-e249f409a1b1	12941a3a-e2ca-4fe6-b98f-8c9f4b2a9410	\N	2026-12-03	\N	\N	f		\N	\N
f3d6b3fa-a760-4c3a-aaeb-0324ea1abc30	SALE	21	21	DIR-SO-20261119-0003	Direct Sale to Al Madina	2026-11-19 10:17:46.574+05:30	\N	5	2a71b41f-6981-4b9c-bf7c-0170497693fd	\N	2448aea3-cec2-4270-a932-e249f409a1b1	785addbf-6c36-4d89-9932-7a43753f95e9	\N	2026-12-03	\N	\N	f		\N	\N
f5b79130-14d6-4cdd-baec-efa1be638021	SALE	1	1	DIR-SO-20261119-0001	Direct Sale to Al Madina	2026-11-19 07:01:06.522+05:30	\N	5	2a71b41f-6981-4b9c-bf7c-0170497693fd	\N	2448aea3-cec2-4270-a932-e249f409a1b1	785addbf-6c36-4d89-9932-7a43753f95e9	\N	2026-12-03	\N	\N	f		\N	\N
f645c603-c70c-4d61-a959-4843665265c4	RECEIPT	50	18000	4354		2026-11-19 06:52:54.299+05:30	1a14d1ef-77a9-40f9-ba60-5dc55f638dca	3	12941a3a-e2ca-4fe6-b98f-8c9f4b2a9410	68e626a1-8554-4211-b9f7-0c37a3e3abcd	2448aea3-cec2-4270-a932-e249f409a1b1	79b0827e-ea12-4f96-8869-fcf3385ede30	\N	2026-12-03	\N	\N	f		\N	\N
fdb303e4-86a2-4713-8821-0e854469293d	ADJUSTMENT	470	14100	ADJ-RECON-179632	[Physical Count Reconciliation] System: 480 Tray (14400 eggs) -> Actual: 10 Tray (300 eggs) | Diff: -470 Tray (-14100 eggs) | Reason: Physical Cycle Count Discrepancy. [Key: RECON-1796325893968-DSK94W]	2026-12-04 00:54:54.004+05:30	\N	1	79b0827e-ea12-4f96-8869-fcf3385ede30	e674f360-28c8-4794-a04b-e60936a049c4	2448aea3-cec2-4270-a932-e249f409a1b1	12941a3a-e2ca-4fe6-b98f-8c9f4b2a9410	\N	2026-12-03	\N	\N	f		\N	\N
1ae835b3-b5e9-4f28-875d-69f7d4d33545	PRODUCTION_OUTPUT	30	30	PRD-20261205-0001	Production PRD-20261205-0001: 30 eggs from sehz` (india, raw batch 567)	2026-12-05 20:06:42.598338+05:30	a045ea2c-ea0b-428e-bf62-24b81485e32b	1	12941a3a-e2ca-4fe6-b98f-8c9f4b2a9410	\N	86716156-0220-4636-9030-d3dc996a0b07	79b0827e-ea12-4f96-8869-fcf3385ede30	\N	2026-12-05	\N	\N	f		\N	37f824ff-32b7-40dc-ad27-e6c39b22e710
d453f7fb-49be-439e-a982-97d692ddcd52	TRANSFER	30	30	DISPATCH-261205		2026-12-05 20:07:34.58843+05:30	a045ea2c-ea0b-428e-bf62-24b81485e32b	1	785addbf-6c36-4d89-9932-7a43753f95e9	4f143fed-0d7b-4cae-967a-7eaa608b1b17	86716156-0220-4636-9030-d3dc996a0b07	12941a3a-e2ca-4fe6-b98f-8c9f4b2a9410	9cef796f-cf25-4742-92a9-63d7dca2df86	2026-12-05	\N	\N	f		\N	\N
7bfaeec0-ec90-4c71-8573-4c0a2680d05d	PRODUCTION_OUTPUT	360	360	PRD-20261201-0001	Production PRD-20261201-0001: 360 eggs from sehz` (india, raw batch 1)	2026-12-06 20:10:09.273942+05:30	3866b417-1eee-4e80-b3e5-d8689dc7da98	1	12941a3a-e2ca-4fe6-b98f-8c9f4b2a9410	\N	3b663caf-9523-47c6-9d97-87aa306bf8e6	79b0827e-ea12-4f96-8869-fcf3385ede30	\N	2026-12-01	\N	\N	f		\N	a0d6c6f5-94a2-4419-9ba3-a661c9271aeb
2844e26f-4fc1-4385-8eeb-55316fb97421	TRANSFER	5	150	DISPATCH-261206		2026-12-06 20:12:02.928256+05:30	3866b417-1eee-4e80-b3e5-d8689dc7da98	1	2d91bcd9-a35f-402b-b817-cff7ae15e816	e674f360-28c8-4794-a04b-e60936a049c4	3b663caf-9523-47c6-9d97-87aa306bf8e6	12941a3a-e2ca-4fe6-b98f-8c9f4b2a9410	2fcf5aa7-f621-4bf6-aed0-4b605532d4a7	2026-12-06	\N	\N	f		\N	\N
4d8205a6-87b2-4ad7-99bb-5e00f2f084f6	SALE	1	1	DEL-DEL-20261207-0001	Delivery for Order SO-20261119-0002	2026-12-07 01:46:51.884748+05:30	3866b417-1eee-4e80-b3e5-d8689dc7da98	1	2a71b41f-6981-4b9c-bf7c-0170497693fd	4f143fed-0d7b-4cae-967a-7eaa608b1b17	3b663caf-9523-47c6-9d97-87aa306bf8e6	12941a3a-e2ca-4fe6-b98f-8c9f4b2a9410	\N	2026-12-07	\N	\N	f		\N	\N
f1cc85cb-8edf-47df-b703-3ed91a6ad442	SALE	11	11	DIR-SO-20261207-0001	Direct Sale to Mihad madina	2026-12-07 02:20:13.411135+05:30	\N	7	a5afce01-5685-44d1-aeb7-6dfc6b55c010	4f143fed-0d7b-4cae-967a-7eaa608b1b17	2448aea3-cec2-4270-a932-e249f409a1b1	2d91bcd9-a35f-402b-b817-cff7ae15e816	\N	2026-12-07	\N	\N	f		\N	\N
\.


--
-- Data for Name: api_stockreturnrequest; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.api_stockreturnrequest (id, quantity, base_quantity, reason, status, created_at, confirmed_at, batch_id, confirmed_by_id, created_by_id, movement_id, packaging_unit_id, product_id, salesman_id, warehouse_id) FROM stdin;
\.


--
-- Data for Name: api_supplier; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.api_supplier (id, supplier_code, name, contact_person, phone, email, address, is_active, created_at, updated_at, city, country, credit_limit, opening_balance, postcode, state, supplier_type, trn) FROM stdin;
5487de52-09af-4fee-acd6-f6f3c27e5f8e	56	madin	manmager	9876545	aboobackermihad@gmail.com		t	2026-12-04 18:17:39.853+05:30	2026-12-04 18:17:39.853+05:30	dubi	United Arab Emirates	0.00	0.00			CREDIT	76545678987654
6e155c85-3c8f-4acb-933f-0810310a3d6d	678976	seha	manger	2345876543	seha@gmail.com		t	2026-11-19 06:35:53.833+05:30	2026-11-19 06:35:53.833+05:30	Dubai	United Arab Emirates	0.00	0.00	98767	Dubai	CASH	87654312345
\.


--
-- Data for Name: api_user; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.api_user (id, password, last_login, is_superuser, email, first_name, last_name, role, phone_number, is_staff, is_active, date_joined) FROM stdin;
1	pbkdf2_sha256$1500000$KX2xoEexx1J11GFMHNwfg7$VYPVlAICyydIQ9nBF15V6xtZhJEQHFqyb04pHA5/E6k=	2026-11-19 04:45:02.422+05:30	t	owner@jadeed.ae	Hamad	Al Nuaimi	OWNER	+971501110001	t	t	2026-11-04 23:56:18.949+05:30
2	pbkdf2_sha256$1500000$7oZ2ZcG77wrTNYjbexKiKm$NJ+6zZH/vFxnwWlm8qdjRONjCx4r5ZvkNX3Erfq1ubQ=	2026-11-19 05:41:14.054+05:30	f	manager@jadeed.ae	Sultan	Al Shamsi	MANAGER	+971502220002	t	t	2026-11-04 23:56:20.088+05:30
3	pbkdf2_sha256$1500000$nxlK0Dl6RpzezLP8fN1XYy$B9D8aQtFmZ7c7NRExxd1shiDyZGnBbte6dJUR0GFCxw=	2026-11-19 05:41:14.116+05:30	f	warehouse@jadeed.ae	Bilal	Ahmed	WAREHOUSE	+971504440004	f	t	2026-11-04 23:56:22.596+05:30
4	pbkdf2_sha256$1500000$8MXokp4tqnCOBqOepLjkkV$uEDZwBoPX8o+7m9D/WPJ4bviujG1lkqbaLwtPE7AJX4=	2026-11-19 05:41:13.535+05:30	t	mihadbornio@me.com			OWNER		t	t	2026-11-04 23:58:46.029+05:30
5	pbkdf2_sha256$1500000$83Kh5kdKJ3O6MRqYlpA6xZ$/MPFw48Ioffzgreu2u8JM57EeR5EJt7LPYNHoqpvV/U=	\N	f	noafal@jadeed.ae	ahmad	noufal	SALESMAN	505000123	f	t	2026-11-19 05:51:43.917+05:30
6	pbkdf2_sha256$1500000$ICw512hDejulHYshwh1bNt$MatVeh6tyQwwv3bZHlmkmzZCYPGF4FsQ/FIQpNzCgOU=	\N	f	nafith@jadeed.ae	nafith	napi	ACCOUNTANT	971 67392042343134	f	t	2026-11-20 00:51:19.377+05:30
7	pbkdf2_sha256$1500000$ppF8fB2tL5ZEZvU9DfPdOI$+Xhe0rD4N5DGUg5Lhi8HUUIba1hb+JSOQFYwP5hdkes=	\N	f	mihad@jadeed.ae	Mihad	Bornio	SALESMAN	0505551237	f	t	2026-11-29 09:11:34.168+05:30
\.


--
-- Data for Name: api_user_groups; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.api_user_groups (id, user_id, group_id) FROM stdin;
\.


--
-- Data for Name: api_user_user_permissions; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.api_user_user_permissions (id, user_id, permission_id) FROM stdin;
\.


--
-- Data for Name: api_warehouse; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.api_warehouse (id, name, location, is_active, created_at, updated_at) FROM stdin;
e8746873-7d4a-455a-8eab-0c3fa0119e3c	Jadeed al jazeera	Al jurf 1 Ajman UAE	t	2026-11-19 06:33:05.29+05:30	2026-11-19 06:33:05.29+05:30
\.


--
-- Data for Name: auth_group; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.auth_group (id, name) FROM stdin;
\.


--
-- Data for Name: auth_group_permissions; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.auth_group_permissions (id, group_id, permission_id) FROM stdin;
\.


--
-- Data for Name: auth_permission; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.auth_permission (id, name, content_type_id, codename) FROM stdin;
1	Can add log entry	1	add_logentry
2	Can change log entry	1	change_logentry
3	Can delete log entry	1	delete_logentry
4	Can view log entry	1	view_logentry
5	Can add permission	3	add_permission
6	Can change permission	3	change_permission
7	Can delete permission	3	delete_permission
8	Can view permission	3	view_permission
9	Can add group	2	add_group
10	Can change group	2	change_group
11	Can delete group	2	delete_group
12	Can view group	2	view_group
13	Can add content type	4	add_contenttype
14	Can change content type	4	change_contenttype
15	Can delete content type	4	delete_contenttype
16	Can view content type	4	view_contenttype
17	Can add session	5	add_session
18	Can change session	5	change_session
19	Can delete session	5	delete_session
20	Can view session	5	view_session
21	Can add Blacklisted Token	6	add_blacklistedtoken
22	Can change Blacklisted Token	6	change_blacklistedtoken
23	Can delete Blacklisted Token	6	delete_blacklistedtoken
24	Can view Blacklisted Token	6	view_blacklistedtoken
25	Can add Outstanding Token	7	add_outstandingtoken
26	Can change Outstanding Token	7	change_outstandingtoken
27	Can delete Outstanding Token	7	delete_outstandingtoken
28	Can view Outstanding Token	7	view_outstandingtoken
29	Can add user	45	add_user
30	Can change user	45	change_user
31	Can delete user	45	delete_user
32	Can view user	45	view_user
33	Can add Packaging Unit	31	add_packagingunit
34	Can change Packaging Unit	31	change_packagingunit
35	Can delete Packaging Unit	31	delete_packagingunit
36	Can view Packaging Unit	31	view_packagingunit
37	Can add Product	34	add_product
38	Can change Product	34	change_product
39	Can delete Product	34	delete_product
40	Can view Product	34	view_product
41	Can add Supplier	44	add_supplier
42	Can change Supplier	44	change_supplier
43	Can delete Supplier	44	delete_supplier
44	Can view Supplier	44	view_supplier
45	Can add Customer	13	add_customer
46	Can change Customer	13	change_customer
47	Can delete Customer	13	delete_customer
48	Can view Customer	13	view_customer
49	Can add Product Price	35	add_productprice
50	Can change Product Price	35	change_productprice
51	Can delete Product Price	35	delete_productprice
52	Can view Product Price	35	view_productprice
53	Can add Warehouse	46	add_warehouse
54	Can change Warehouse	46	change_warehouse
55	Can delete Warehouse	46	delete_warehouse
56	Can view Warehouse	46	view_warehouse
57	Can add Stock Batch	40	add_stockbatch
58	Can change Stock Batch	40	change_stockbatch
59	Can delete Stock Batch	40	delete_stockbatch
60	Can view Stock Batch	40	view_stockbatch
61	Can add Stock Location	41	add_stocklocation
62	Can change Stock Location	41	change_stocklocation
63	Can delete Stock Location	41	delete_stocklocation
64	Can view Stock Location	41	view_stocklocation
65	Can add Stock Movement	42	add_stockmovement
66	Can change Stock Movement	42	change_stockmovement
67	Can delete Stock Movement	42	delete_stockmovement
68	Can view Stock Movement	42	view_stockmovement
69	Can add Damage Record	16	add_damagerecord
70	Can change Damage Record	16	change_damagerecord
71	Can delete Damage Record	16	delete_damagerecord
72	Can view Damage Record	16	view_damagerecord
73	Can add Stock Return Request	43	add_stockreturnrequest
74	Can change Stock Return Request	43	change_stockreturnrequest
75	Can delete Stock Return Request	43	delete_stockreturnrequest
76	Can view Stock Return Request	43	view_stockreturnrequest
77	Can add Delivery	17	add_delivery
78	Can change Delivery	17	change_delivery
79	Can delete Delivery	17	delete_delivery
80	Can view Delivery	17	view_delivery
81	Can add Invoice	22	add_invoice
82	Can change Invoice	22	change_invoice
83	Can delete Invoice	22	delete_invoice
84	Can view Invoice	22	view_invoice
85	Can add Invoice Item	24	add_invoiceitem
86	Can change Invoice Item	24	change_invoiceitem
87	Can delete Invoice Item	24	delete_invoiceitem
88	Can view Invoice Item	24	view_invoiceitem
89	Can add Sales Order	38	add_salesorder
90	Can change Sales Order	38	change_salesorder
91	Can delete Sales Order	38	delete_salesorder
92	Can view Sales Order	38	view_salesorder
93	Can add Sales Order Item	39	add_salesorderitem
94	Can change Sales Order Item	39	change_salesorderitem
95	Can delete Sales Order Item	39	delete_salesorderitem
96	Can view Sales Order Item	39	view_salesorderitem
97	Can add Delivery Item	18	add_deliveryitem
98	Can change Delivery Item	18	change_deliveryitem
99	Can delete Delivery Item	18	delete_deliveryitem
100	Can view Delivery Item	18	view_deliveryitem
101	Can add Cash Handover	10	add_cashhandover
102	Can change Cash Handover	10	change_cashhandover
103	Can delete Cash Handover	10	delete_cashhandover
104	Can view Cash Handover	10	view_cashhandover
105	Can add Expense	19	add_expense
106	Can change Expense	19	change_expense
107	Can delete Expense	19	delete_expense
108	Can view Expense	19	view_expense
109	Can add Payment	32	add_payment
110	Can change Payment	32	change_payment
111	Can delete Payment	32	delete_payment
112	Can view Payment	32	view_payment
113	Can add Payment Allocation	33	add_paymentallocation
114	Can change Payment Allocation	33	change_paymentallocation
115	Can delete Payment Allocation	33	delete_paymentallocation
116	Can view Payment Allocation	33	view_paymentallocation
117	Can add Daily Closing	14	add_dailyclosing
118	Can change Daily Closing	14	change_dailyclosing
119	Can delete Daily Closing	14	delete_dailyclosing
120	Can view Daily Closing	14	view_dailyclosing
121	Can add Daily Closing Stock Item	15	add_dailyclosingstockitem
122	Can change Daily Closing Stock Item	15	change_dailyclosingstockitem
123	Can delete Daily Closing Stock Item	15	delete_dailyclosingstockitem
124	Can view Daily Closing Stock Item	15	view_dailyclosingstockitem
125	Can add Purchase Order	36	add_purchaseorder
126	Can change Purchase Order	36	change_purchaseorder
127	Can delete Purchase Order	36	delete_purchaseorder
128	Can view Purchase Order	36	view_purchaseorder
129	Can add Purchase Order Item	37	add_purchaseorderitem
130	Can change Purchase Order Item	37	change_purchaseorderitem
131	Can delete Purchase Order Item	37	delete_purchaseorderitem
132	Can view Purchase Order Item	37	view_purchaseorderitem
133	Can add Goods Receipt Note	21	add_goodsreceiptnote
134	Can change Goods Receipt Note	21	change_goodsreceiptnote
135	Can delete Goods Receipt Note	21	delete_goodsreceiptnote
136	Can view Goods Receipt Note	21	view_goodsreceiptnote
137	Can add Goods Receipt Item	20	add_goodsreceiptitem
138	Can change Goods Receipt Item	20	change_goodsreceiptitem
139	Can delete Goods Receipt Item	20	delete_goodsreceiptitem
140	Can view Goods Receipt Item	20	view_goodsreceiptitem
141	Can add Bill	8	add_bill
142	Can change Bill	8	change_bill
143	Can delete Bill	8	delete_bill
144	Can view Bill	8	view_bill
145	Can add Bill Payment	9	add_billpayment
146	Can change Bill Payment	9	change_billpayment
147	Can delete Bill Payment	9	delete_billpayment
148	Can view Bill Payment	9	view_billpayment
149	Can add Country of Origin	12	add_countryoforigin
150	Can change Country of Origin	12	change_countryoforigin
151	Can delete Country of Origin	12	delete_countryoforigin
152	Can view Country of Origin	12	view_countryoforigin
153	Can add Origin Egg Size / Grade	26	add_originegggrade
154	Can change Origin Egg Size / Grade	26	change_originegggrade
155	Can delete Origin Egg Size / Grade	26	delete_originegggrade
156	Can view Origin Egg Size / Grade	26	view_originegggrade
157	Can add Origin Supplier	30	add_originsupplier
158	Can change Origin Supplier	30	change_originsupplier
159	Can delete Origin Supplier	30	delete_originsupplier
160	Can view Origin Supplier	30	view_originsupplier
161	Can add Origin Stock Receipt	29	add_originstockreceipt
162	Can change Origin Stock Receipt	29	change_originstockreceipt
163	Can delete Origin Stock Receipt	29	delete_originstockreceipt
164	Can view Origin Stock Receipt	29	view_originstockreceipt
165	Can add Origin Brand / Product	25	add_originbrandproduct
166	Can change Origin Brand / Product	25	change_originbrandproduct
167	Can delete Origin Brand / Product	25	delete_originbrandproduct
168	Can view Origin Brand / Product	25	view_originbrandproduct
169	Can add Origin Packaging Unit	27	add_originpackagingunit
170	Can change Origin Packaging Unit	27	change_originpackagingunit
171	Can delete Origin Packaging Unit	27	delete_originpackagingunit
172	Can view Origin Packaging Unit	27	view_originpackagingunit
173	Can add Origin Stock Adjustment	28	add_originstockadjustment
174	Can change Origin Stock Adjustment	28	change_originstockadjustment
175	Can delete Origin Stock Adjustment	28	delete_originstockadjustment
176	Can view Origin Stock Adjustment	28	view_originstockadjustment
177	Can add Company Tax Profile	11	add_companytaxprofile
178	Can change Company Tax Profile	11	change_companytaxprofile
179	Can delete Company Tax Profile	11	delete_companytaxprofile
180	Can view Company Tax Profile	11	view_companytaxprofile
181	Can add Invoice Audit Log	23	add_invoiceauditlog
182	Can change Invoice Audit Log	23	change_invoiceauditlog
183	Can delete Invoice Audit Log	23	delete_invoiceauditlog
184	Can view Invoice Audit Log	23	view_invoiceauditlog
185	Can add Production Batch	48	add_productionbatch
186	Can change Production Batch	48	change_productionbatch
187	Can delete Production Batch	48	delete_productionbatch
188	Can view Production Batch	48	view_productionbatch
189	Can add Invoice Item Origin Trace	47	add_invoiceitemorigintrace
190	Can change Invoice Item Origin Trace	47	change_invoiceitemorigintrace
191	Can delete Invoice Item Origin Trace	47	delete_invoiceitemorigintrace
192	Can view Invoice Item Origin Trace	47	view_invoiceitemorigintrace
193	Can add Production Source Item	49	add_productionsourceitem
194	Can change Production Source Item	49	change_productionsourceitem
195	Can delete Production Source Item	49	delete_productionsourceitem
196	Can view Production Source Item	49	view_productionsourceitem
197	Can add Stock Movement Origin Trace	50	add_stockmovementorigintrace
198	Can change Stock Movement Origin Trace	50	change_stockmovementorigintrace
199	Can delete Stock Movement Origin Trace	50	delete_stockmovementorigintrace
200	Can view Stock Movement Origin Trace	50	view_stockmovementorigintrace
201	Can add Production Consumption	51	add_productionconsumption
202	Can change Production Consumption	51	change_productionconsumption
203	Can delete Production Consumption	51	delete_productionconsumption
204	Can view Production Consumption	51	view_productionconsumption
\.


--
-- Data for Name: django_admin_log; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.django_admin_log (id, action_time, object_id, object_repr, action_flag, change_message, content_type_id, user_id) FROM stdin;
\.


--
-- Data for Name: django_content_type; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.django_content_type (id, app_label, model) FROM stdin;
1	admin	logentry
2	auth	group
3	auth	permission
4	contenttypes	contenttype
5	sessions	session
6	token_blacklist	blacklistedtoken
7	token_blacklist	outstandingtoken
8	api	bill
9	api	billpayment
10	api	cashhandover
11	api	companytaxprofile
12	api	countryoforigin
13	api	customer
14	api	dailyclosing
15	api	dailyclosingstockitem
16	api	damagerecord
17	api	delivery
18	api	deliveryitem
19	api	expense
20	api	goodsreceiptitem
21	api	goodsreceiptnote
22	api	invoice
23	api	invoiceauditlog
24	api	invoiceitem
25	api	originbrandproduct
26	api	originegggrade
27	api	originpackagingunit
28	api	originstockadjustment
29	api	originstockreceipt
30	api	originsupplier
31	api	packagingunit
32	api	payment
33	api	paymentallocation
34	api	product
35	api	productprice
36	api	purchaseorder
37	api	purchaseorderitem
38	api	salesorder
39	api	salesorderitem
40	api	stockbatch
41	api	stocklocation
42	api	stockmovement
43	api	stockreturnrequest
44	api	supplier
45	api	user
46	api	warehouse
47	api	invoiceitemorigintrace
48	api	productionbatch
49	api	productionsourceitem
50	api	stockmovementorigintrace
51	api	productionconsumption
\.


--
-- Data for Name: django_migrations; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.django_migrations (id, app, name, applied) FROM stdin;
1	contenttypes	0001_initial	2026-12-05 00:04:26.478222+05:30
2	contenttypes	0002_remove_content_type_name	2026-12-05 00:04:26.497939+05:30
3	auth	0001_initial	2026-12-05 00:04:26.552928+05:30
4	auth	0002_alter_permission_name_max_length	2026-12-05 00:04:26.560642+05:30
5	auth	0003_alter_user_email_max_length	2026-12-05 00:04:26.56564+05:30
6	auth	0004_alter_user_username_opts	2026-12-05 00:04:26.570844+05:30
7	auth	0005_alter_user_last_login_null	2026-12-05 00:04:26.579499+05:30
8	auth	0006_require_contenttypes_0002	2026-12-05 00:04:26.580714+05:30
9	auth	0007_alter_validators_add_error_messages	2026-12-05 00:04:26.585412+05:30
10	auth	0008_alter_user_username_max_length	2026-12-05 00:04:26.589796+05:30
11	auth	0009_alter_user_last_name_max_length	2026-12-05 00:04:26.594875+05:30
12	auth	0010_alter_group_name_max_length	2026-12-05 00:04:26.602199+05:30
13	auth	0011_update_proxy_permissions	2026-12-05 00:04:26.60758+05:30
14	auth	0012_alter_user_first_name_max_length	2026-12-05 00:04:26.612464+05:30
15	api	0001_initial	2026-12-05 00:04:26.644905+05:30
16	admin	0001_initial	2026-12-05 00:04:26.665498+05:30
17	admin	0002_logentry_remove_auto_add	2026-12-05 00:04:26.672909+05:30
18	admin	0003_logentry_add_action_flag_choices	2026-12-05 00:04:26.679158+05:30
19	api	0002_packagingunit_product_supplier_customer_productprice	2026-12-05 00:04:26.751533+05:30
20	api	0003_alter_customer_customer_code_and_more	2026-12-05 00:04:26.770928+05:30
21	api	0004_warehouse_stockbatch_stocklocation_stockmovement_and_more	2026-12-05 00:04:26.947827+05:30
22	api	0005_delivery_invoice_invoiceitem_salesorder_and_more	2026-12-05 00:04:27.205127+05:30
23	api	0006_cashhandover_expense_payment_paymentallocation	2026-12-05 00:04:27.373267+05:30
24	api	0007_dailyclosing_dailyclosingstockitem	2026-12-05 00:04:27.452379+05:30
25	api	0008_purchaseorder_purchaseorderitem	2026-12-05 00:04:27.553834+05:30
26	api	0009_alter_purchaseorder_vat_rate_and_more	2026-12-05 00:04:27.634777+05:30
27	api	0010_goodsreceiptnote_goodsreceiptitem	2026-12-05 00:04:27.736043+05:30
28	api	0011_invoiceitem_cost_price_invoiceitem_is_cost_estimated_and_more	2026-12-05 00:04:27.894922+05:30
29	api	0012_salesorder_idempotency_key	2026-12-05 00:04:27.92564+05:30
30	api	0013_origin_country_supplier_stock	2026-12-05 00:04:28.300604+05:30
31	api	0014_origin_shipment_editing_and_config	2026-12-05 00:04:29.176329+05:30
32	api	0015_stockmovement_transfer_audit_fields	2026-12-05 00:04:29.278919+05:30
33	api	0016_manual_sales_invoice_entry	2026-12-05 00:04:30.514882+05:30
34	api	0017_supplier_fields_sync	2026-12-05 00:04:30.630714+05:30
35	sessions	0001_initial	2026-12-05 00:04:30.63983+05:30
36	token_blacklist	0001_initial	2026-12-05 00:04:30.749209+05:30
37	token_blacklist	0002_outstandingtoken_jti_hex	2026-12-05 00:04:30.781656+05:30
38	token_blacklist	0003_auto_20171017_2007	2026-12-05 00:04:30.834414+05:30
39	token_blacklist	0004_auto_20171017_2013	2026-12-05 00:04:30.872794+05:30
40	token_blacklist	0005_remove_outstandingtoken_jti	2026-12-05 00:04:30.911889+05:30
41	token_blacklist	0006_auto_20171017_2113	2026-12-05 00:04:31.000692+05:30
42	token_blacklist	0007_auto_20171017_2214	2026-12-05 00:04:31.104575+05:30
43	token_blacklist	0008_migrate_to_bigautofield	2026-12-05 00:04:31.204667+05:30
44	token_blacklist	0010_fix_migrate_to_bigautofield	2026-12-05 00:04:31.286527+05:30
45	token_blacklist	0011_linearizes_history	2026-12-05 00:04:31.289662+05:30
46	token_blacklist	0012_alter_outstandingtoken_user	2026-12-05 00:04:31.343702+05:30
47	token_blacklist	0013_alter_blacklistedtoken_options_and_more	2026-12-05 00:04:31.550551+05:30
50	api	0018_invoice_payment_mode	2026-12-05 01:58:30.698961+05:30
51	api	0019_connected_inventory_stage1	2026-12-05 02:13:34.596724+05:30
52	api	0020_raw_receipt_optional_grade_and_unique_batch	2026-12-05 19:25:31.048683+05:30
\.


--
-- Data for Name: django_session; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.django_session (session_key, session_data, expire_date) FROM stdin;
\.


--
-- Data for Name: token_blacklist_blacklistedtoken; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.token_blacklist_blacklistedtoken (id, blacklisted_at, token_id) FROM stdin;
1	2026-12-05 20:50:09.57527+05:30	4
2	2026-12-05 22:40:20.987867+05:30	5
3	2026-12-06 20:01:16.858825+05:30	6
4	2026-12-06 20:16:26.654078+05:30	7
5	2026-12-06 20:17:14.873084+05:30	8
6	2026-12-07 01:36:15.736724+05:30	9
7	2026-12-07 01:49:18.357027+05:30	10
8	2026-12-07 01:50:02.373205+05:30	11
9	2026-12-07 02:07:32.507249+05:30	12
10	2026-12-07 02:07:41.974567+05:30	16
11	2026-12-07 02:08:06.169399+05:30	17
12	2026-12-07 02:18:52.082043+05:30	1
\.


--
-- Data for Name: token_blacklist_outstandingtoken; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.token_blacklist_outstandingtoken (id, token, created_at, expires_at, user_id, jti) FROM stdin;
1	eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJ0b2tlbl90eXBlIjoicmVmcmVzaCIsImV4cCI6MTc5NzA4NTM3NywiaWF0IjoxNzk2NDgwNTc3LCJqdGkiOiI2ZThmYmNjMGJhN2E0N2M1ODg5YzZmNGEwNGRkNTNmZCIsInVzZXJfaWQiOiI3In0.rPgTZzp_9AsHOb2ssD3mqxSXDnqqFgdD_PICwDK79Ak	2026-12-05 19:52:57.823555+05:30	2026-12-12 19:52:57+05:30	7	6e8fbcc0ba7a47c5889c6f4a04dd53fd
2	eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJ0b2tlbl90eXBlIjoicmVmcmVzaCIsImV4cCI6MTc5NzA4NTc4MywiaWF0IjoxNzk2NDgwOTgzLCJqdGkiOiI4ZTE2NjFiNDU5Nzg0NGU5YmMxYjlkYTU1MGJmOTEzZCIsInVzZXJfaWQiOiI0In0.pj45VTGLmi66RHNvURcxSUkWvOwHebs_6_79pT06ua8	2026-12-05 19:59:43.987829+05:30	2026-12-12 19:59:43+05:30	4	8e1661b4597844e9bc1b9da550bf913d
3	eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJ0b2tlbl90eXBlIjoicmVmcmVzaCIsImV4cCI6MTc5NzA4NTgxNSwiaWF0IjoxNzk2NDgxMDE1LCJqdGkiOiI4Y2IyNDBlOTE1MmY0MzA3ODM3ZGUyZDA0OTdhYmY4ZiIsInVzZXJfaWQiOiI0In0.izHqNAdFgYKHqsza3c8lmAQGCQiVmEDk3UuuOzQo2A4	2026-12-05 20:00:15.274116+05:30	2026-12-12 20:00:15+05:30	4	8cb240e9152f4307837de2d0497abf8f
4	eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJ0b2tlbl90eXBlIjoicmVmcmVzaCIsImV4cCI6MTc5NzA4MzU1NiwiaWF0IjoxNzk2NDc4NzU2LCJqdGkiOiIwYTFkZTk4MWVmZWI0ZmUxYWI5NDE4OGVhOWY0Y2EyZSIsInVzZXJfaWQiOiIxIiwiZW1haWwiOiJvd25lckBqYWRlZWQuYWUiLCJyb2xlIjoiT1dORVIiLCJmdWxsX25hbWUiOiJIYW1hZCBBbCBOdWFpbWkifQ.5utcuJTzbdt_WCWQSeAOQv6l-AVE7cZodpAZV11evQI	2026-12-05 20:50:09.503765+05:30	2026-12-12 19:22:36+05:30	1	0a1de981efeb4fe1ab94188ea9f4ca2e
5	eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJ0b2tlbl90eXBlIjoicmVmcmVzaCIsImV4cCI6MTc5NzA4ODgwOSwiaWF0IjoxNzk2NDg0MDA5LCJqdGkiOiI4MDRlODU4NjdmNTk0NzJlODM3Y2ZlNmEwYWEzZTdhYiIsInVzZXJfaWQiOiIxIiwiZW1haWwiOiJvd25lckBqYWRlZWQuYWUiLCJyb2xlIjoiT1dORVIiLCJmdWxsX25hbWUiOiJIYW1hZCBBbCBOdWFpbWkifQ.12WaGrgB1JEB5wDklVlVENBCmLg3fBb5kVd84XCRi3s	2026-12-05 20:50:09.503765+05:30	2026-12-12 20:50:09+05:30	1	804e85867f59472e837cfe6a0aa3e7ab
6	eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJ0b2tlbl90eXBlIjoicmVmcmVzaCIsImV4cCI6MTc5NzA5NTQyMCwiaWF0IjoxNzk2NDkwNjIwLCJqdGkiOiI4ZjA2ODUzNTVjMWM0NzYxYmViMTRhZGRmZTY2YzBkZCIsInVzZXJfaWQiOiIxIiwiZW1haWwiOiJvd25lckBqYWRlZWQuYWUiLCJyb2xlIjoiT1dORVIiLCJmdWxsX25hbWUiOiJIYW1hZCBBbCBOdWFpbWkifQ.lG4eSybvdcAvHuQUh5Jez4ul7VZt8FrOcPN40htqGJY	2026-12-05 22:40:20.906065+05:30	2026-12-12 22:40:20+05:30	1	8f0685355c1c4761beb14addfe66c0dd
7	eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJ0b2tlbl90eXBlIjoicmVmcmVzaCIsImV4cCI6MTc5NzE3MjI3NiwiaWF0IjoxNzk2NTY3NDc2LCJqdGkiOiJkMDU1ZGVkOTE0Y2Q0YmZmOWI2ZGZlNjgwNTAzZjA2ZiIsInVzZXJfaWQiOiIxIiwiZW1haWwiOiJvd25lckBqYWRlZWQuYWUiLCJyb2xlIjoiT1dORVIiLCJmdWxsX25hbWUiOiJIYW1hZCBBbCBOdWFpbWkifQ.AChEn2vjOPPyKsQC2p6MelIGF3Qx42i80sHG2Xe248I	2026-12-06 20:01:16.722685+05:30	2026-12-13 20:01:16+05:30	1	d055ded914cd4bff9b6dfe680503f06f
8	eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJ0b2tlbl90eXBlIjoicmVmcmVzaCIsImV4cCI6MTc5NzE3MzE5MywiaWF0IjoxNzk2NTY4MzkzLCJqdGkiOiI1ZGE1NDBmYjcwYzI0ZjZkYWEyNGNhOGQ2NDkzYTM1MSIsInVzZXJfaWQiOiI3In0.ZQ20RE0qrL-3_cgRqTKUu_vL60o8RP9BJ-UhdTU0HkE	2026-12-06 20:16:33.475289+05:30	2026-12-13 20:16:33+05:30	7	5da540fb70c24f6daa24ca8d6493a351
9	eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJ0b2tlbl90eXBlIjoicmVmcmVzaCIsImV4cCI6MTc5NzE3MzIzOCwiaWF0IjoxNzk2NTY4NDM4LCJqdGkiOiI5MDgyMmNiMmNlZjY0MTM0OTQ4NzVhMzMxZTdhZDcwNiIsInVzZXJfaWQiOiIxIn0.kE8DuMvRIi0sqAMtcykUTCRqaOXmhK5T_imsKywME-M	2026-12-06 20:17:18.225868+05:30	2026-12-13 20:17:18+05:30	1	90822cb2cef6413494875a331e7ad706
10	eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJ0b2tlbl90eXBlIjoicmVmcmVzaCIsImV4cCI6MTc5NzE5MjM3NCwiaWF0IjoxNzk2NTg3NTc0LCJqdGkiOiJiYTQ2YzI4ZjE5M2Y0YzA4YTNmNDdlMTM0YWNjZTU3OSIsInVzZXJfaWQiOiIxIiwiZW1haWwiOiJvd25lckBqYWRlZWQuYWUiLCJyb2xlIjoiT1dORVIiLCJmdWxsX25hbWUiOiJIYW1hZCBBbCBOdWFpbWkifQ.AdeJxAKD2CIJ20m8E3JOFCSwA6K8-fnlQ_eQ9MRsy8E	2026-12-07 01:36:14.982657+05:30	2026-12-14 01:36:14+05:30	1	ba46c28f193f4c08a3f47e134acce579
11	eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJ0b2tlbl90eXBlIjoicmVmcmVzaCIsImV4cCI6MTc5NzE5MzE2MSwiaWF0IjoxNzk2NTg4MzYxLCJqdGkiOiI4MjA1ZjUzZmEwZmI0N2U5OTgyYjAxZWFlMWE0ODdkZCIsInVzZXJfaWQiOiI3In0.M1x6o8TbZ86ykzZoBv5gp96IYlxvkFueBSIQR2Qj4Xc	2026-12-07 01:49:21.382747+05:30	2026-12-14 01:49:21+05:30	7	8205f53fa0fb47e9982b01eae1a487dd
12	eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJ0b2tlbl90eXBlIjoicmVmcmVzaCIsImV4cCI6MTc5NzE5MzIwNSwiaWF0IjoxNzk2NTg4NDA1LCJqdGkiOiI3Zjk5MDhmMDEwMWI0ZDQwOGEyOTU0ZGM1ZDVhMWEyNSIsInVzZXJfaWQiOiIxIn0.NMse4aNhZT7jEsEE5xwfaDHn4ZyGqeGOVG8tU9XdVKw	2026-12-07 01:50:05.379084+05:30	2026-12-14 01:50:05+05:30	1	7f9908f0101b4d408a2954dc5d5a1a25
13	eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJ0b2tlbl90eXBlIjoicmVmcmVzaCIsImV4cCI6MTc5NzE5MzY0NywiaWF0IjoxNzk2NTg4ODQ3LCJqdGkiOiIzNTcyN2MxNjliNGE0OTVkYTFlNTJhYmEyMzc2YjhjYSIsInVzZXJfaWQiOiIxIn0.iWrktO4x2c1Vs5qP3dIbG8uPOXUTdTR2tTGt2suJ1fA	2026-12-07 01:57:27.235711+05:30	2026-12-14 01:57:27+05:30	1	35727c169b4a495da1e52aba2376b8ca
14	eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJ0b2tlbl90eXBlIjoicmVmcmVzaCIsImV4cCI6MTc5NzE5MzY4OCwiaWF0IjoxNzk2NTg4ODg4LCJqdGkiOiI1MzIxODJmZDEzN2M0NWMxYmQ4MzFlYzRmZDQ4NTE2ZiIsInVzZXJfaWQiOiIxIn0.U7v0_D_GEx42VHw_YoIwMryhgbtKla_eOKb9byTZpi0	2026-12-07 01:58:08.25617+05:30	2026-12-14 01:58:08+05:30	1	532182fd137c45c1bd831ec4fd48516f
15	eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJ0b2tlbl90eXBlIjoicmVmcmVzaCIsImV4cCI6MTc5NzE5Mzc0MSwiaWF0IjoxNzk2NTg4OTQxLCJqdGkiOiIwOTE4MTk4YTk2YWQ0YzViOWUzZmJhNGZhYzI4YzAwMCIsInVzZXJfaWQiOiIxIn0.33F88Q5YQTGy8YLJz57c2wFmwipwe4fSOwEDc6BmTVc	2026-12-07 01:59:01.686236+05:30	2026-12-14 01:59:01+05:30	1	0918198a96ad4c5b9e3fba4fac28c000
16	eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJ0b2tlbl90eXBlIjoicmVmcmVzaCIsImV4cCI6MTc5NzE5NDI1NywiaWF0IjoxNzk2NTg5NDU3LCJqdGkiOiJjOGRmNWQxODBlOTk0NWRlODc4NjdiNzVjZWMzMDZjMCIsInVzZXJfaWQiOiIxIn0.XgVjj_WCx2t3iV_7-rbM4f0nEAdn61Uc99d-zvzW-BM	2026-12-07 02:07:37.083493+05:30	2026-12-14 02:07:37+05:30	1	c8df5d180e9945de87867b75cec306c0
17	eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJ0b2tlbl90eXBlIjoicmVmcmVzaCIsImV4cCI6MTc5NzE5NDI2NSwiaWF0IjoxNzk2NTg5NDY1LCJqdGkiOiIwOTIwM2E1YzY3ZDA0MTdiOTVhN2YzYjdkNDRlZjhjMSIsInVzZXJfaWQiOiI3In0.Pheko2R63NKUEt8l2mK_gNT3xA9ZN29Hyb9bK1AoUwc	2026-12-07 02:07:45.905107+05:30	2026-12-14 02:07:45+05:30	7	09203a5c67d0417b95a7f3b7d44ef8c1
18	eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJ0b2tlbl90eXBlIjoicmVmcmVzaCIsImV4cCI6MTc5NzE5NDI5MiwiaWF0IjoxNzk2NTg5NDkyLCJqdGkiOiIyMmQwZDk1ZGMyODg0YzYyYjA2ZjU5YjIxYTI3MTQzNSIsInVzZXJfaWQiOiIxIn0.ONfMMWzb7kvjqrJc4yjAsUdHqm1c4HevjAcmN7u-Y58	2026-12-07 02:08:12.060186+05:30	2026-12-14 02:08:12+05:30	1	22d0d95dc2884c62b06f59b21a271435
19	eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJ0b2tlbl90eXBlIjoicmVmcmVzaCIsImV4cCI6MTc5NzE5NDMyOSwiaWF0IjoxNzk2NTg5NTI5LCJqdGkiOiI3NmFhOTEzZGZiYzA0M2ZhOWJlZmJhM2U4YmEyZTMyNiIsInVzZXJfaWQiOiIxIn0.DCQHS1Vok5oASUCXAZGH5mVu6JRqZpw-wFktJyNh5Bw	2026-12-07 02:08:49.045472+05:30	2026-12-14 02:08:49+05:30	1	76aa913dfbc043fa9befba3e8ba2e326
20	eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJ0b2tlbl90eXBlIjoicmVmcmVzaCIsImV4cCI6MTc5NzE5NDcxNCwiaWF0IjoxNzk2NTg5OTE0LCJqdGkiOiJiNDUyMzQzNGYyMTk0M2VmOWE1YTIyYmFiMTM1OTkwMyIsInVzZXJfaWQiOiIxIn0.SK9AZmnPzZOV56bjkUMVrYXgcHBA10y2cvXthlSmv_k	2026-12-07 02:15:14.992858+05:30	2026-12-14 02:15:14+05:30	1	b4523434f21943ef9a5a22bab1359903
21	eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJ0b2tlbl90eXBlIjoicmVmcmVzaCIsImV4cCI6MTc5NzE5NDc5NiwiaWF0IjoxNzk2NTg5OTk2LCJqdGkiOiIwZjhjNDFjODJkMDU0NGIwYjQyY2M4NDkzY2E3N2QzMCIsInVzZXJfaWQiOiIxIn0.PT1LIsb_HQ6dTWtdyrouBQkkFQWxybBA7b36etyEsto	2026-12-07 02:16:36.994571+05:30	2026-12-14 02:16:36+05:30	1	0f8c41c82d0544b0b42cc8493ca77d30
22	eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJ0b2tlbl90eXBlIjoicmVmcmVzaCIsImV4cCI6MTc5NzE5NDkzMiwiaWF0IjoxNzk2NTkwMTMyLCJqdGkiOiI3OGJhN2ZmNjY1ZDg0MzIxYWYwYTFmOTg1NjdhOTBlOCIsInVzZXJfaWQiOiI3IiwiZW1haWwiOiJtaWhhZEBqYWRlZWQuYWUiLCJyb2xlIjoiU0FMRVNNQU4iLCJmdWxsX25hbWUiOiJNaWhhZCBCb3JuaW8ifQ.mb0hOlauUD5VilQb9uGpDvYvP1kp0pNyC2_EldaH-a8	2026-12-07 02:18:52.052804+05:30	2026-12-14 02:18:52+05:30	7	78ba7ff665d84321af0a1f98567a90e8
\.


--
-- Name: api_user_groups_id_seq; Type: SEQUENCE SET; Schema: public; Owner: postgres
--

SELECT pg_catalog.setval('public.api_user_groups_id_seq', 1, false);


--
-- Name: api_user_id_seq; Type: SEQUENCE SET; Schema: public; Owner: postgres
--

SELECT pg_catalog.setval('public.api_user_id_seq', 7, true);


--
-- Name: api_user_user_permissions_id_seq; Type: SEQUENCE SET; Schema: public; Owner: postgres
--

SELECT pg_catalog.setval('public.api_user_user_permissions_id_seq', 1, false);


--
-- Name: auth_group_id_seq; Type: SEQUENCE SET; Schema: public; Owner: postgres
--

SELECT pg_catalog.setval('public.auth_group_id_seq', 1, false);


--
-- Name: auth_group_permissions_id_seq; Type: SEQUENCE SET; Schema: public; Owner: postgres
--

SELECT pg_catalog.setval('public.auth_group_permissions_id_seq', 1, false);


--
-- Name: auth_permission_id_seq; Type: SEQUENCE SET; Schema: public; Owner: postgres
--

SELECT pg_catalog.setval('public.auth_permission_id_seq', 204, true);


--
-- Name: django_admin_log_id_seq; Type: SEQUENCE SET; Schema: public; Owner: postgres
--

SELECT pg_catalog.setval('public.django_admin_log_id_seq', 1, false);


--
-- Name: django_content_type_id_seq; Type: SEQUENCE SET; Schema: public; Owner: postgres
--

SELECT pg_catalog.setval('public.django_content_type_id_seq', 51, true);


--
-- Name: django_migrations_id_seq; Type: SEQUENCE SET; Schema: public; Owner: postgres
--

SELECT pg_catalog.setval('public.django_migrations_id_seq', 52, true);


--
-- Name: token_blacklist_blacklistedtoken_id_seq; Type: SEQUENCE SET; Schema: public; Owner: postgres
--

SELECT pg_catalog.setval('public.token_blacklist_blacklistedtoken_id_seq', 12, true);


--
-- Name: token_blacklist_outstandingtoken_id_seq; Type: SEQUENCE SET; Schema: public; Owner: postgres
--

SELECT pg_catalog.setval('public.token_blacklist_outstandingtoken_id_seq', 22, true);


--
-- Name: api_bill api_bill_bill_number_key; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_bill
    ADD CONSTRAINT api_bill_bill_number_key UNIQUE (bill_number);


--
-- Name: api_bill api_bill_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_bill
    ADD CONSTRAINT api_bill_pkey PRIMARY KEY (id);


--
-- Name: api_billpayment api_billpayment_payment_number_key; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_billpayment
    ADD CONSTRAINT api_billpayment_payment_number_key UNIQUE (payment_number);


--
-- Name: api_billpayment api_billpayment_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_billpayment
    ADD CONSTRAINT api_billpayment_pkey PRIMARY KEY (id);


--
-- Name: api_cashhandover api_cashhandover_handover_number_key; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_cashhandover
    ADD CONSTRAINT api_cashhandover_handover_number_key UNIQUE (handover_number);


--
-- Name: api_cashhandover api_cashhandover_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_cashhandover
    ADD CONSTRAINT api_cashhandover_pkey PRIMARY KEY (id);


--
-- Name: api_companytaxprofile api_companytaxprofile_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_companytaxprofile
    ADD CONSTRAINT api_companytaxprofile_pkey PRIMARY KEY (id);


--
-- Name: api_countryoforigin api_countryoforigin_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_countryoforigin
    ADD CONSTRAINT api_countryoforigin_pkey PRIMARY KEY (id);


--
-- Name: api_customer api_customer_customer_code_key; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_customer
    ADD CONSTRAINT api_customer_customer_code_key UNIQUE (customer_code);


--
-- Name: api_customer api_customer_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_customer
    ADD CONSTRAINT api_customer_pkey PRIMARY KEY (id);


--
-- Name: api_dailyclosing api_dailyclosing_closing_number_key; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_dailyclosing
    ADD CONSTRAINT api_dailyclosing_closing_number_key UNIQUE (closing_number);


--
-- Name: api_dailyclosing api_dailyclosing_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_dailyclosing
    ADD CONSTRAINT api_dailyclosing_pkey PRIMARY KEY (id);


--
-- Name: api_dailyclosing api_dailyclosing_salesman_id_closing_date_6a326d81_uniq; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_dailyclosing
    ADD CONSTRAINT api_dailyclosing_salesman_id_closing_date_6a326d81_uniq UNIQUE (salesman_id, closing_date);


--
-- Name: api_dailyclosingstockitem api_dailyclosingstockite_daily_closing_id_product_63d8c4bb_uniq; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_dailyclosingstockitem
    ADD CONSTRAINT api_dailyclosingstockite_daily_closing_id_product_63d8c4bb_uniq UNIQUE (daily_closing_id, product_id);


--
-- Name: api_dailyclosingstockitem api_dailyclosingstockitem_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_dailyclosingstockitem
    ADD CONSTRAINT api_dailyclosingstockitem_pkey PRIMARY KEY (id);


--
-- Name: api_damagerecord api_damagerecord_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_damagerecord
    ADD CONSTRAINT api_damagerecord_pkey PRIMARY KEY (id);


--
-- Name: api_delivery api_delivery_delivery_number_key; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_delivery
    ADD CONSTRAINT api_delivery_delivery_number_key UNIQUE (delivery_number);


--
-- Name: api_delivery api_delivery_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_delivery
    ADD CONSTRAINT api_delivery_pkey PRIMARY KEY (id);


--
-- Name: api_deliveryitem api_deliveryitem_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_deliveryitem
    ADD CONSTRAINT api_deliveryitem_pkey PRIMARY KEY (id);


--
-- Name: api_expense api_expense_expense_number_key; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_expense
    ADD CONSTRAINT api_expense_expense_number_key UNIQUE (expense_number);


--
-- Name: api_expense api_expense_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_expense
    ADD CONSTRAINT api_expense_pkey PRIMARY KEY (id);


--
-- Name: api_goodsreceiptitem api_goodsreceiptitem_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_goodsreceiptitem
    ADD CONSTRAINT api_goodsreceiptitem_pkey PRIMARY KEY (id);


--
-- Name: api_goodsreceiptnote api_goodsreceiptnote_grn_number_key; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_goodsreceiptnote
    ADD CONSTRAINT api_goodsreceiptnote_grn_number_key UNIQUE (grn_number);


--
-- Name: api_goodsreceiptnote api_goodsreceiptnote_idempotency_key_key; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_goodsreceiptnote
    ADD CONSTRAINT api_goodsreceiptnote_idempotency_key_key UNIQUE (idempotency_key);


--
-- Name: api_goodsreceiptnote api_goodsreceiptnote_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_goodsreceiptnote
    ADD CONSTRAINT api_goodsreceiptnote_pkey PRIMARY KEY (id);


--
-- Name: api_invoice api_invoice_idempotency_key_key; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_invoice
    ADD CONSTRAINT api_invoice_idempotency_key_key UNIQUE (idempotency_key);


--
-- Name: api_invoice api_invoice_invoice_number_key; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_invoice
    ADD CONSTRAINT api_invoice_invoice_number_key UNIQUE (invoice_number);


--
-- Name: api_invoice api_invoice_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_invoice
    ADD CONSTRAINT api_invoice_pkey PRIMARY KEY (id);


--
-- Name: api_invoiceauditlog api_invoiceauditlog_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_invoiceauditlog
    ADD CONSTRAINT api_invoiceauditlog_pkey PRIMARY KEY (id);


--
-- Name: api_invoiceitem api_invoiceitem_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_invoiceitem
    ADD CONSTRAINT api_invoiceitem_pkey PRIMARY KEY (id);


--
-- Name: api_originbrandproduct api_originbrandproduct_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_originbrandproduct
    ADD CONSTRAINT api_originbrandproduct_pkey PRIMARY KEY (id);


--
-- Name: api_originegggrade api_originegggrade_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_originegggrade
    ADD CONSTRAINT api_originegggrade_pkey PRIMARY KEY (id);


--
-- Name: api_originpackagingunit api_originpackagingunit_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_originpackagingunit
    ADD CONSTRAINT api_originpackagingunit_pkey PRIMARY KEY (id);


--
-- Name: api_originstockadjustment api_originstockadjustment_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_originstockadjustment
    ADD CONSTRAINT api_originstockadjustment_pkey PRIMARY KEY (id);


--
-- Name: api_originstockreceipt api_originstockreceipt_idempotency_key_key; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_originstockreceipt
    ADD CONSTRAINT api_originstockreceipt_idempotency_key_key UNIQUE (idempotency_key);


--
-- Name: api_originstockreceipt api_originstockreceipt_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_originstockreceipt
    ADD CONSTRAINT api_originstockreceipt_pkey PRIMARY KEY (id);


--
-- Name: api_originstockreceipt api_originstockreceipt_receipt_number_key; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_originstockreceipt
    ADD CONSTRAINT api_originstockreceipt_receipt_number_key UNIQUE (receipt_number);


--
-- Name: api_originsupplier api_originsupplier_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_originsupplier
    ADD CONSTRAINT api_originsupplier_pkey PRIMARY KEY (id);


--
-- Name: api_originsupplier api_originsupplier_supplier_code_key; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_originsupplier
    ADD CONSTRAINT api_originsupplier_supplier_code_key UNIQUE (supplier_code);


--
-- Name: api_packagingunit api_packagingunit_name_key; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_packagingunit
    ADD CONSTRAINT api_packagingunit_name_key UNIQUE (name);


--
-- Name: api_packagingunit api_packagingunit_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_packagingunit
    ADD CONSTRAINT api_packagingunit_pkey PRIMARY KEY (id);


--
-- Name: api_payment api_payment_idempotency_key_key; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_payment
    ADD CONSTRAINT api_payment_idempotency_key_key UNIQUE (idempotency_key);


--
-- Name: api_payment api_payment_payment_number_key; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_payment
    ADD CONSTRAINT api_payment_payment_number_key UNIQUE (payment_number);


--
-- Name: api_payment api_payment_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_payment
    ADD CONSTRAINT api_payment_pkey PRIMARY KEY (id);


--
-- Name: api_paymentallocation api_paymentallocation_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_paymentallocation
    ADD CONSTRAINT api_paymentallocation_pkey PRIMARY KEY (id);


--
-- Name: api_product api_product_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_product
    ADD CONSTRAINT api_product_pkey PRIMARY KEY (id);


--
-- Name: api_product api_product_product_code_key; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_product
    ADD CONSTRAINT api_product_product_code_key UNIQUE (product_code);


--
-- Name: api_productionbatch api_productionbatch_idempotency_key_key; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_productionbatch
    ADD CONSTRAINT api_productionbatch_idempotency_key_key UNIQUE (idempotency_key);


--
-- Name: api_productionbatch api_productionbatch_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_productionbatch
    ADD CONSTRAINT api_productionbatch_pkey PRIMARY KEY (id);


--
-- Name: api_productionbatch api_productionbatch_production_number_key; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_productionbatch
    ADD CONSTRAINT api_productionbatch_production_number_key UNIQUE (production_number);


--
-- Name: api_productionconsumption api_productionconsumptio_production_batch_id_sour_c8d30584_uniq; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_productionconsumption
    ADD CONSTRAINT api_productionconsumptio_production_batch_id_sour_c8d30584_uniq UNIQUE (production_batch_id, source_receipt_id);


--
-- Name: api_productionconsumption api_productionconsumption_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_productionconsumption
    ADD CONSTRAINT api_productionconsumption_pkey PRIMARY KEY (id);


--
-- Name: api_productprice api_productprice_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_productprice
    ADD CONSTRAINT api_productprice_pkey PRIMARY KEY (id);


--
-- Name: api_productprice api_productprice_product_id_packaging_uni_fcea2583_uniq; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_productprice
    ADD CONSTRAINT api_productprice_product_id_packaging_uni_fcea2583_uniq UNIQUE (product_id, packaging_unit_id, effective_from);


--
-- Name: api_purchaseorder api_purchaseorder_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_purchaseorder
    ADD CONSTRAINT api_purchaseorder_pkey PRIMARY KEY (id);


--
-- Name: api_purchaseorder api_purchaseorder_po_number_key; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_purchaseorder
    ADD CONSTRAINT api_purchaseorder_po_number_key UNIQUE (po_number);


--
-- Name: api_purchaseorderitem api_purchaseorderitem_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_purchaseorderitem
    ADD CONSTRAINT api_purchaseorderitem_pkey PRIMARY KEY (id);


--
-- Name: api_salesorder api_salesorder_idempotency_key_key; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_salesorder
    ADD CONSTRAINT api_salesorder_idempotency_key_key UNIQUE (idempotency_key);


--
-- Name: api_salesorder api_salesorder_order_number_key; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_salesorder
    ADD CONSTRAINT api_salesorder_order_number_key UNIQUE (order_number);


--
-- Name: api_salesorder api_salesorder_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_salesorder
    ADD CONSTRAINT api_salesorder_pkey PRIMARY KEY (id);


--
-- Name: api_salesorderitem api_salesorderitem_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_salesorderitem
    ADD CONSTRAINT api_salesorderitem_pkey PRIMARY KEY (id);


--
-- Name: api_stockbatch api_stockbatch_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_stockbatch
    ADD CONSTRAINT api_stockbatch_pkey PRIMARY KEY (id);


--
-- Name: api_stockbatch api_stockbatch_warehouse_id_product_id__b448f26c_uniq; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_stockbatch
    ADD CONSTRAINT api_stockbatch_warehouse_id_product_id__b448f26c_uniq UNIQUE (warehouse_id, product_id, batch_number);


--
-- Name: api_stocklocation api_stocklocation_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_stocklocation
    ADD CONSTRAINT api_stocklocation_pkey PRIMARY KEY (id);


--
-- Name: api_stocklocation api_stocklocation_salesman_id_key; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_stocklocation
    ADD CONSTRAINT api_stocklocation_salesman_id_key UNIQUE (salesman_id);


--
-- Name: api_stocklocation api_stocklocation_warehouse_id_key; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_stocklocation
    ADD CONSTRAINT api_stocklocation_warehouse_id_key UNIQUE (warehouse_id);


--
-- Name: api_stockmovement api_stockmovement_idempotency_key_key; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_stockmovement
    ADD CONSTRAINT api_stockmovement_idempotency_key_key UNIQUE (idempotency_key);


--
-- Name: api_stockmovement api_stockmovement_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_stockmovement
    ADD CONSTRAINT api_stockmovement_pkey PRIMARY KEY (id);


--
-- Name: api_stockreturnrequest api_stockreturnrequest_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_stockreturnrequest
    ADD CONSTRAINT api_stockreturnrequest_pkey PRIMARY KEY (id);


--
-- Name: api_supplier api_supplier_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_supplier
    ADD CONSTRAINT api_supplier_pkey PRIMARY KEY (id);


--
-- Name: api_supplier api_supplier_supplier_code_key; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_supplier
    ADD CONSTRAINT api_supplier_supplier_code_key UNIQUE (supplier_code);


--
-- Name: api_user api_user_email_key; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_user
    ADD CONSTRAINT api_user_email_key UNIQUE (email);


--
-- Name: api_user_groups api_user_groups_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_user_groups
    ADD CONSTRAINT api_user_groups_pkey PRIMARY KEY (id);


--
-- Name: api_user_groups api_user_groups_user_id_group_id_9c7ddfb5_uniq; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_user_groups
    ADD CONSTRAINT api_user_groups_user_id_group_id_9c7ddfb5_uniq UNIQUE (user_id, group_id);


--
-- Name: api_user api_user_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_user
    ADD CONSTRAINT api_user_pkey PRIMARY KEY (id);


--
-- Name: api_user_user_permissions api_user_user_permissions_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_user_user_permissions
    ADD CONSTRAINT api_user_user_permissions_pkey PRIMARY KEY (id);


--
-- Name: api_user_user_permissions api_user_user_permissions_user_id_permission_id_a06dd704_uniq; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_user_user_permissions
    ADD CONSTRAINT api_user_user_permissions_user_id_permission_id_a06dd704_uniq UNIQUE (user_id, permission_id);


--
-- Name: api_warehouse api_warehouse_name_key; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_warehouse
    ADD CONSTRAINT api_warehouse_name_key UNIQUE (name);


--
-- Name: api_warehouse api_warehouse_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_warehouse
    ADD CONSTRAINT api_warehouse_pkey PRIMARY KEY (id);


--
-- Name: auth_group auth_group_name_key; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.auth_group
    ADD CONSTRAINT auth_group_name_key UNIQUE (name);


--
-- Name: auth_group_permissions auth_group_permissions_group_id_permission_id_0cd325b0_uniq; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.auth_group_permissions
    ADD CONSTRAINT auth_group_permissions_group_id_permission_id_0cd325b0_uniq UNIQUE (group_id, permission_id);


--
-- Name: auth_group_permissions auth_group_permissions_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.auth_group_permissions
    ADD CONSTRAINT auth_group_permissions_pkey PRIMARY KEY (id);


--
-- Name: auth_group auth_group_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.auth_group
    ADD CONSTRAINT auth_group_pkey PRIMARY KEY (id);


--
-- Name: auth_permission auth_permission_content_type_id_codename_01ab375a_uniq; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.auth_permission
    ADD CONSTRAINT auth_permission_content_type_id_codename_01ab375a_uniq UNIQUE (content_type_id, codename);


--
-- Name: auth_permission auth_permission_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.auth_permission
    ADD CONSTRAINT auth_permission_pkey PRIMARY KEY (id);


--
-- Name: django_admin_log django_admin_log_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.django_admin_log
    ADD CONSTRAINT django_admin_log_pkey PRIMARY KEY (id);


--
-- Name: django_content_type django_content_type_app_label_model_76bd3d3b_uniq; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.django_content_type
    ADD CONSTRAINT django_content_type_app_label_model_76bd3d3b_uniq UNIQUE (app_label, model);


--
-- Name: django_content_type django_content_type_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.django_content_type
    ADD CONSTRAINT django_content_type_pkey PRIMARY KEY (id);


--
-- Name: django_migrations django_migrations_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.django_migrations
    ADD CONSTRAINT django_migrations_pkey PRIMARY KEY (id);


--
-- Name: django_session django_session_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.django_session
    ADD CONSTRAINT django_session_pkey PRIMARY KEY (session_key);


--
-- Name: token_blacklist_blacklistedtoken token_blacklist_blacklistedtoken_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.token_blacklist_blacklistedtoken
    ADD CONSTRAINT token_blacklist_blacklistedtoken_pkey PRIMARY KEY (id);


--
-- Name: token_blacklist_blacklistedtoken token_blacklist_blacklistedtoken_token_id_key; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.token_blacklist_blacklistedtoken
    ADD CONSTRAINT token_blacklist_blacklistedtoken_token_id_key UNIQUE (token_id);


--
-- Name: token_blacklist_outstandingtoken token_blacklist_outstandingtoken_jti_hex_d9bdf6f7_uniq; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.token_blacklist_outstandingtoken
    ADD CONSTRAINT token_blacklist_outstandingtoken_jti_hex_d9bdf6f7_uniq UNIQUE (jti);


--
-- Name: token_blacklist_outstandingtoken token_blacklist_outstandingtoken_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.token_blacklist_outstandingtoken
    ADD CONSTRAINT token_blacklist_outstandingtoken_pkey PRIMARY KEY (id);


--
-- Name: api_paymentallocation unique_payment_invoice_allocation; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_paymentallocation
    ADD CONSTRAINT unique_payment_invoice_allocation UNIQUE (payment_id, invoice_id);


--
-- Name: api_bill_bill_number_bd1dafaa_like; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_bill_bill_number_bd1dafaa_like ON public.api_bill USING btree (bill_number varchar_pattern_ops);


--
-- Name: api_bill_category_069d22ea; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_bill_category_069d22ea ON public.api_bill USING btree (category);


--
-- Name: api_bill_category_069d22ea_like; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_bill_category_069d22ea_like ON public.api_bill USING btree (category varchar_pattern_ops);


--
-- Name: api_bill_created_by_id_ffc4e3d3; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_bill_created_by_id_ffc4e3d3 ON public.api_bill USING btree (created_by_id);


--
-- Name: api_bill_goods_receipt_id_844e53b9; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_bill_goods_receipt_id_844e53b9 ON public.api_bill USING btree (goods_receipt_id);


--
-- Name: api_bill_purchase_order_id_9f557084; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_bill_purchase_order_id_9f557084 ON public.api_bill USING btree (purchase_order_id);


--
-- Name: api_bill_status_38812750; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_bill_status_38812750 ON public.api_bill USING btree (status);


--
-- Name: api_bill_status_38812750_like; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_bill_status_38812750_like ON public.api_bill USING btree (status varchar_pattern_ops);


--
-- Name: api_bill_supplier_id_2cb9c326; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_bill_supplier_id_2cb9c326 ON public.api_bill USING btree (supplier_id);


--
-- Name: api_billpayment_bill_id_1f8ea96c; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_billpayment_bill_id_1f8ea96c ON public.api_billpayment USING btree (bill_id);


--
-- Name: api_billpayment_paid_by_id_2b5cea47; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_billpayment_paid_by_id_2b5cea47 ON public.api_billpayment USING btree (paid_by_id);


--
-- Name: api_billpayment_payment_number_79b4bd36_like; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_billpayment_payment_number_79b4bd36_like ON public.api_billpayment USING btree (payment_number varchar_pattern_ops);


--
-- Name: api_billpayment_status_4d6bb055; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_billpayment_status_4d6bb055 ON public.api_billpayment USING btree (status);


--
-- Name: api_billpayment_status_4d6bb055_like; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_billpayment_status_4d6bb055_like ON public.api_billpayment USING btree (status varchar_pattern_ops);


--
-- Name: api_cashhandover_handover_number_0eedc3d6_like; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_cashhandover_handover_number_0eedc3d6_like ON public.api_cashhandover USING btree (handover_number varchar_pattern_ops);


--
-- Name: api_cashhandover_received_by_id_43192666; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_cashhandover_received_by_id_43192666 ON public.api_cashhandover USING btree (received_by_id);


--
-- Name: api_cashhandover_salesman_id_0fb70ee5; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_cashhandover_salesman_id_0fb70ee5 ON public.api_cashhandover USING btree (salesman_id);


--
-- Name: api_cashhandover_status_1dc5146c; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_cashhandover_status_1dc5146c ON public.api_cashhandover USING btree (status);


--
-- Name: api_cashhandover_status_1dc5146c_like; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_cashhandover_status_1dc5146c_like ON public.api_cashhandover USING btree (status varchar_pattern_ops);


--
-- Name: api_companytaxprofile_updated_by_id_2ef7e3d2; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_companytaxprofile_updated_by_id_2ef7e3d2 ON public.api_companytaxprofile USING btree (updated_by_id);


--
-- Name: api_countryoforigin_created_by_id_7bcdc12b; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_countryoforigin_created_by_id_7bcdc12b ON public.api_countryoforigin USING btree (created_by_id);


--
-- Name: api_countryoforigin_is_active_2ebac0c3; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_countryoforigin_is_active_2ebac0c3 ON public.api_countryoforigin USING btree (is_active);


--
-- Name: api_countryoforigin_name_7ff93950; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_countryoforigin_name_7ff93950 ON public.api_countryoforigin USING btree (name);


--
-- Name: api_countryoforigin_name_7ff93950_like; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_countryoforigin_name_7ff93950_like ON public.api_countryoforigin USING btree (name varchar_pattern_ops);


--
-- Name: api_customer_assigned_salesman_id_c5ca300b; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_customer_assigned_salesman_id_c5ca300b ON public.api_customer USING btree (assigned_salesman_id);


--
-- Name: api_customer_customer_code_90386444_like; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_customer_customer_code_90386444_like ON public.api_customer USING btree (customer_code varchar_pattern_ops);


--
-- Name: api_customer_name_2f51cc5a; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_customer_name_2f51cc5a ON public.api_customer USING btree (name);


--
-- Name: api_customer_name_2f51cc5a_like; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_customer_name_2f51cc5a_like ON public.api_customer USING btree (name varchar_pattern_ops);


--
-- Name: api_dailyclosing_closing_date_73533401; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_dailyclosing_closing_date_73533401 ON public.api_dailyclosing USING btree (closing_date);


--
-- Name: api_dailyclosing_closing_number_c86b84a4_like; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_dailyclosing_closing_number_c86b84a4_like ON public.api_dailyclosing USING btree (closing_number varchar_pattern_ops);


--
-- Name: api_dailyclosing_reviewed_by_id_88d2d576; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_dailyclosing_reviewed_by_id_88d2d576 ON public.api_dailyclosing USING btree (reviewed_by_id);


--
-- Name: api_dailyclosing_salesman_id_1e73e213; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_dailyclosing_salesman_id_1e73e213 ON public.api_dailyclosing USING btree (salesman_id);


--
-- Name: api_dailyclosing_status_e6abbd21; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_dailyclosing_status_e6abbd21 ON public.api_dailyclosing USING btree (status);


--
-- Name: api_dailyclosing_status_e6abbd21_like; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_dailyclosing_status_e6abbd21_like ON public.api_dailyclosing USING btree (status varchar_pattern_ops);


--
-- Name: api_dailyclosingstockitem_daily_closing_id_4682d98c; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_dailyclosingstockitem_daily_closing_id_4682d98c ON public.api_dailyclosingstockitem USING btree (daily_closing_id);


--
-- Name: api_dailyclosingstockitem_product_id_e097f870; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_dailyclosingstockitem_product_id_e097f870 ON public.api_dailyclosingstockitem USING btree (product_id);


--
-- Name: api_damagerecord_batch_id_9624b7e8; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_damagerecord_batch_id_9624b7e8 ON public.api_damagerecord USING btree (batch_id);


--
-- Name: api_damagerecord_location_id_061bb5bf; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_damagerecord_location_id_061bb5bf ON public.api_damagerecord USING btree (location_id);


--
-- Name: api_damagerecord_movement_id_1ab1c828; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_damagerecord_movement_id_1ab1c828 ON public.api_damagerecord USING btree (movement_id);


--
-- Name: api_damagerecord_packaging_unit_id_1f1da5c8; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_damagerecord_packaging_unit_id_1f1da5c8 ON public.api_damagerecord USING btree (packaging_unit_id);


--
-- Name: api_damagerecord_product_id_fdeb7d44; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_damagerecord_product_id_fdeb7d44 ON public.api_damagerecord USING btree (product_id);


--
-- Name: api_damagerecord_reported_by_id_8925d243; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_damagerecord_reported_by_id_8925d243 ON public.api_damagerecord USING btree (reported_by_id);


--
-- Name: api_delivery_delivered_by_id_476d6f0f; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_delivery_delivered_by_id_476d6f0f ON public.api_delivery USING btree (delivered_by_id);


--
-- Name: api_delivery_delivery_number_5cdb4ee7_like; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_delivery_delivery_number_5cdb4ee7_like ON public.api_delivery USING btree (delivery_number varchar_pattern_ops);


--
-- Name: api_delivery_order_id_12f4315f; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_delivery_order_id_12f4315f ON public.api_delivery USING btree (order_id);


--
-- Name: api_delivery_salesman_id_890f56b6; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_delivery_salesman_id_890f56b6 ON public.api_delivery USING btree (salesman_id);


--
-- Name: api_delivery_status_9df6d67d; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_delivery_status_9df6d67d ON public.api_delivery USING btree (status);


--
-- Name: api_delivery_status_9df6d67d_like; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_delivery_status_9df6d67d_like ON public.api_delivery USING btree (status varchar_pattern_ops);


--
-- Name: api_delivery_warehouse_id_dcd09927; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_delivery_warehouse_id_dcd09927 ON public.api_delivery USING btree (warehouse_id);


--
-- Name: api_deliveryitem_delivery_id_9e8b8b10; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_deliveryitem_delivery_id_9e8b8b10 ON public.api_deliveryitem USING btree (delivery_id);


--
-- Name: api_deliveryitem_movement_id_4a1d89ff; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_deliveryitem_movement_id_4a1d89ff ON public.api_deliveryitem USING btree (movement_id);


--
-- Name: api_deliveryitem_order_item_id_857d49ed; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_deliveryitem_order_item_id_857d49ed ON public.api_deliveryitem USING btree (order_item_id);


--
-- Name: api_expense_approved_by_id_3a983704; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_expense_approved_by_id_3a983704 ON public.api_expense USING btree (approved_by_id);


--
-- Name: api_expense_expense_number_d0a72169_like; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_expense_expense_number_d0a72169_like ON public.api_expense USING btree (expense_number varchar_pattern_ops);


--
-- Name: api_expense_recorded_by_id_3f77b9f0; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_expense_recorded_by_id_3f77b9f0 ON public.api_expense USING btree (recorded_by_id);


--
-- Name: api_expense_status_f40c8741; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_expense_status_f40c8741 ON public.api_expense USING btree (status);


--
-- Name: api_expense_status_f40c8741_like; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_expense_status_f40c8741_like ON public.api_expense USING btree (status varchar_pattern_ops);


--
-- Name: api_goodsreceiptitem_goods_receipt_id_0fc065bc; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_goodsreceiptitem_goods_receipt_id_0fc065bc ON public.api_goodsreceiptitem USING btree (goods_receipt_id);


--
-- Name: api_goodsreceiptitem_packaging_unit_id_0a2e2018; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_goodsreceiptitem_packaging_unit_id_0a2e2018 ON public.api_goodsreceiptitem USING btree (packaging_unit_id);


--
-- Name: api_goodsreceiptitem_product_id_cddd9191; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_goodsreceiptitem_product_id_cddd9191 ON public.api_goodsreceiptitem USING btree (product_id);


--
-- Name: api_goodsreceiptitem_purchase_order_item_id_518cb036; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_goodsreceiptitem_purchase_order_item_id_518cb036 ON public.api_goodsreceiptitem USING btree (purchase_order_item_id);


--
-- Name: api_goodsreceiptitem_stock_movement_id_74898d43; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_goodsreceiptitem_stock_movement_id_74898d43 ON public.api_goodsreceiptitem USING btree (stock_movement_id);


--
-- Name: api_goodsreceiptnote_grn_number_c4816900_like; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_goodsreceiptnote_grn_number_c4816900_like ON public.api_goodsreceiptnote USING btree (grn_number varchar_pattern_ops);


--
-- Name: api_goodsreceiptnote_idempotency_key_8fd107eb_like; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_goodsreceiptnote_idempotency_key_8fd107eb_like ON public.api_goodsreceiptnote USING btree (idempotency_key varchar_pattern_ops);


--
-- Name: api_goodsreceiptnote_purchase_order_id_2596506e; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_goodsreceiptnote_purchase_order_id_2596506e ON public.api_goodsreceiptnote USING btree (purchase_order_id);


--
-- Name: api_goodsreceiptnote_received_by_id_672d8822; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_goodsreceiptnote_received_by_id_672d8822 ON public.api_goodsreceiptnote USING btree (received_by_id);


--
-- Name: api_goodsreceiptnote_status_4edfa417; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_goodsreceiptnote_status_4edfa417 ON public.api_goodsreceiptnote USING btree (status);


--
-- Name: api_goodsreceiptnote_status_4edfa417_like; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_goodsreceiptnote_status_4edfa417_like ON public.api_goodsreceiptnote USING btree (status varchar_pattern_ops);


--
-- Name: api_goodsreceiptnote_supplier_id_7ed88d77; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_goodsreceiptnote_supplier_id_7ed88d77 ON public.api_goodsreceiptnote USING btree (supplier_id);


--
-- Name: api_goodsreceiptnote_warehouse_id_c72e6762; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_goodsreceiptnote_warehouse_id_c72e6762 ON public.api_goodsreceiptnote USING btree (warehouse_id);


--
-- Name: api_invoice_created_by_id_2da52342; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_invoice_created_by_id_2da52342 ON public.api_invoice USING btree (created_by_id);


--
-- Name: api_invoice_customer_id_8ce28caf; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_invoice_customer_id_8ce28caf ON public.api_invoice USING btree (customer_id);


--
-- Name: api_invoice_delivery_id_c7b27613; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_invoice_delivery_id_c7b27613 ON public.api_invoice USING btree (delivery_id);


--
-- Name: api_invoice_external_reference_e392250d; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_invoice_external_reference_e392250d ON public.api_invoice USING btree (external_reference);


--
-- Name: api_invoice_external_reference_e392250d_like; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_invoice_external_reference_e392250d_like ON public.api_invoice USING btree (external_reference varchar_pattern_ops);


--
-- Name: api_invoice_idempotency_key_b2dbb4be_like; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_invoice_idempotency_key_b2dbb4be_like ON public.api_invoice USING btree (idempotency_key varchar_pattern_ops);


--
-- Name: api_invoice_invoice_number_431ad2aa_like; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_invoice_invoice_number_431ad2aa_like ON public.api_invoice USING btree (invoice_number varchar_pattern_ops);


--
-- Name: api_invoice_payment_mode_7e5488a2; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_invoice_payment_mode_7e5488a2 ON public.api_invoice USING btree (payment_mode);


--
-- Name: api_invoice_payment_mode_7e5488a2_like; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_invoice_payment_mode_7e5488a2_like ON public.api_invoice USING btree (payment_mode varchar_pattern_ops);


--
-- Name: api_invoice_sales_order_id_e28d3d32; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_invoice_sales_order_id_e28d3d32 ON public.api_invoice USING btree (sales_order_id);


--
-- Name: api_invoice_source_b9968bc3; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_invoice_source_b9968bc3 ON public.api_invoice USING btree (source);


--
-- Name: api_invoice_source_b9968bc3_like; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_invoice_source_b9968bc3_like ON public.api_invoice USING btree (source varchar_pattern_ops);


--
-- Name: api_invoice_status_97d0a2c1; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_invoice_status_97d0a2c1 ON public.api_invoice USING btree (status);


--
-- Name: api_invoice_status_97d0a2c1_like; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_invoice_status_97d0a2c1_like ON public.api_invoice USING btree (status varchar_pattern_ops);


--
-- Name: api_invoice_stock_salesman_id_75d8bee4; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_invoice_stock_salesman_id_75d8bee4 ON public.api_invoice USING btree (stock_salesman_id);


--
-- Name: api_invoice_stock_warehouse_id_8ca862df; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_invoice_stock_warehouse_id_8ca862df ON public.api_invoice USING btree (stock_warehouse_id);


--
-- Name: api_invoice_updated_by_id_10f7b5c3; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_invoice_updated_by_id_10f7b5c3 ON public.api_invoice USING btree (updated_by_id);


--
-- Name: api_invoiceauditlog_actor_id_1fa2921c; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_invoiceauditlog_actor_id_1fa2921c ON public.api_invoiceauditlog USING btree (actor_id);


--
-- Name: api_invoiceauditlog_created_at_d84f5ca9; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_invoiceauditlog_created_at_d84f5ca9 ON public.api_invoiceauditlog USING btree (created_at);


--
-- Name: api_invoiceauditlog_invoice_id_145c146a; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_invoiceauditlog_invoice_id_145c146a ON public.api_invoiceauditlog USING btree (invoice_id);


--
-- Name: api_invoiceitem_country_of_origin_id_334c2122; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_invoiceitem_country_of_origin_id_334c2122 ON public.api_invoiceitem USING btree (country_of_origin_id);


--
-- Name: api_invoiceitem_invoice_id_cb47c3f8; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_invoiceitem_invoice_id_cb47c3f8 ON public.api_invoiceitem USING btree (invoice_id);


--
-- Name: api_invoiceitem_packaging_unit_id_1ba8fcc1; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_invoiceitem_packaging_unit_id_1ba8fcc1 ON public.api_invoiceitem USING btree (packaging_unit_id);


--
-- Name: api_invoiceitem_product_id_bb1d7f34; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_invoiceitem_product_id_bb1d7f34 ON public.api_invoiceitem USING btree (product_id);


--
-- Name: api_invoiceitem_source_supplier_id_815d5784; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_invoiceitem_source_supplier_id_815d5784 ON public.api_invoiceitem USING btree (source_supplier_id);


--
-- Name: api_invoiceitem_stock_batch_id_6474b152; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_invoiceitem_stock_batch_id_6474b152 ON public.api_invoiceitem USING btree (stock_batch_id);


--
-- Name: api_originbrandproduct_catalog_product_id_d0a02050; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_originbrandproduct_catalog_product_id_d0a02050 ON public.api_originbrandproduct USING btree (catalog_product_id);


--
-- Name: api_originbrandproduct_created_by_id_49fca3ed; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_originbrandproduct_created_by_id_49fca3ed ON public.api_originbrandproduct USING btree (created_by_id);


--
-- Name: api_originbrandproduct_is_active_e13c8de4; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_originbrandproduct_is_active_e13c8de4 ON public.api_originbrandproduct USING btree (is_active);


--
-- Name: api_originbrandproduct_name_ebb8f2bd; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_originbrandproduct_name_ebb8f2bd ON public.api_originbrandproduct USING btree (name);


--
-- Name: api_originbrandproduct_name_ebb8f2bd_like; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_originbrandproduct_name_ebb8f2bd_like ON public.api_originbrandproduct USING btree (name varchar_pattern_ops);


--
-- Name: api_originegggrade_created_by_id_7adfc79f; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_originegggrade_created_by_id_7adfc79f ON public.api_originegggrade USING btree (created_by_id);


--
-- Name: api_originegggrade_is_active_e2c5c067; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_originegggrade_is_active_e2c5c067 ON public.api_originegggrade USING btree (is_active);


--
-- Name: api_originegggrade_name_3d893ad9; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_originegggrade_name_3d893ad9 ON public.api_originegggrade USING btree (name);


--
-- Name: api_originegggrade_name_3d893ad9_like; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_originegggrade_name_3d893ad9_like ON public.api_originegggrade USING btree (name varchar_pattern_ops);


--
-- Name: api_originpackagingunit_created_by_id_b01f1982; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_originpackagingunit_created_by_id_b01f1982 ON public.api_originpackagingunit USING btree (created_by_id);


--
-- Name: api_originpackagingunit_is_active_0f7a9a07; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_originpackagingunit_is_active_0f7a9a07 ON public.api_originpackagingunit USING btree (is_active);


--
-- Name: api_originpackagingunit_name_10316b42; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_originpackagingunit_name_10316b42 ON public.api_originpackagingunit USING btree (name);


--
-- Name: api_originpackagingunit_name_10316b42_like; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_originpackagingunit_name_10316b42_like ON public.api_originpackagingunit USING btree (name varchar_pattern_ops);


--
-- Name: api_originstockadjustment_adjusted_by_id_457fddd1; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_originstockadjustment_adjusted_by_id_457fddd1 ON public.api_originstockadjustment USING btree (adjusted_by_id);


--
-- Name: api_originstockadjustment_created_at_f9e3ec6c; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_originstockadjustment_created_at_f9e3ec6c ON public.api_originstockadjustment USING btree (created_at);


--
-- Name: api_originstockadjustment_receipt_id_7ee9f0fb; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_originstockadjustment_receipt_id_7ee9f0fb ON public.api_originstockadjustment USING btree (receipt_id);


--
-- Name: api_originstockreceipt_batch_reference_91e699de; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_originstockreceipt_batch_reference_91e699de ON public.api_originstockreceipt USING btree (batch_reference);


--
-- Name: api_originstockreceipt_batch_reference_91e699de_like; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_originstockreceipt_batch_reference_91e699de_like ON public.api_originstockreceipt USING btree (batch_reference varchar_pattern_ops);


--
-- Name: api_originstockreceipt_brand_product_id_a4ae2e5c; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_originstockreceipt_brand_product_id_a4ae2e5c ON public.api_originstockreceipt USING btree (brand_product_id);


--
-- Name: api_originstockreceipt_country_id_6638030b; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_originstockreceipt_country_id_6638030b ON public.api_originstockreceipt USING btree (country_id);


--
-- Name: api_originstockreceipt_created_at_25d62eb3; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_originstockreceipt_created_at_25d62eb3 ON public.api_originstockreceipt USING btree (created_at);


--
-- Name: api_originstockreceipt_created_by_id_851b5b3c; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_originstockreceipt_created_by_id_851b5b3c ON public.api_originstockreceipt USING btree (created_by_id);


--
-- Name: api_originstockreceipt_egg_grade_id_e26812de; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_originstockreceipt_egg_grade_id_e26812de ON public.api_originstockreceipt USING btree (egg_grade_id);


--
-- Name: api_originstockreceipt_expiry_date_0302433d; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_originstockreceipt_expiry_date_0302433d ON public.api_originstockreceipt USING btree (expiry_date);


--
-- Name: api_originstockreceipt_idempotency_key_a2358e1a_like; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_originstockreceipt_idempotency_key_a2358e1a_like ON public.api_originstockreceipt USING btree (idempotency_key varchar_pattern_ops);


--
-- Name: api_originstockreceipt_is_reversed_62b16cc9; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_originstockreceipt_is_reversed_62b16cc9 ON public.api_originstockreceipt USING btree (is_reversed);


--
-- Name: api_originstockreceipt_packaging_unit_id_6b14e3b4; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_originstockreceipt_packaging_unit_id_6b14e3b4 ON public.api_originstockreceipt USING btree (packaging_unit_id);


--
-- Name: api_originstockreceipt_po_invoice_reference_379bf393; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_originstockreceipt_po_invoice_reference_379bf393 ON public.api_originstockreceipt USING btree (po_invoice_reference);


--
-- Name: api_originstockreceipt_po_invoice_reference_379bf393_like; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_originstockreceipt_po_invoice_reference_379bf393_like ON public.api_originstockreceipt USING btree (po_invoice_reference varchar_pattern_ops);


--
-- Name: api_originstockreceipt_receipt_date_568cd839; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_originstockreceipt_receipt_date_568cd839 ON public.api_originstockreceipt USING btree (receipt_date);


--
-- Name: api_originstockreceipt_receipt_number_7affb3a4_like; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_originstockreceipt_receipt_number_7affb3a4_like ON public.api_originstockreceipt USING btree (receipt_number varchar_pattern_ops);


--
-- Name: api_originstockreceipt_reversed_by_id_45b7374e; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_originstockreceipt_reversed_by_id_45b7374e ON public.api_originstockreceipt USING btree (reversed_by_id);


--
-- Name: api_originstockreceipt_supplier_id_6725662b; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_originstockreceipt_supplier_id_6725662b ON public.api_originstockreceipt USING btree (supplier_id);


--
-- Name: api_originstockreceipt_warehouse_id_a6aa9eb0; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_originstockreceipt_warehouse_id_a6aa9eb0 ON public.api_originstockreceipt USING btree (warehouse_id);


--
-- Name: api_originsupplier_country_id_13701b52; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_originsupplier_country_id_13701b52 ON public.api_originsupplier USING btree (country_id);


--
-- Name: api_originsupplier_created_by_id_4ef0ccaf; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_originsupplier_created_by_id_4ef0ccaf ON public.api_originsupplier USING btree (created_by_id);


--
-- Name: api_originsupplier_is_active_f82d2a1f; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_originsupplier_is_active_f82d2a1f ON public.api_originsupplier USING btree (is_active);


--
-- Name: api_originsupplier_linked_supplier_id_b847d371; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_originsupplier_linked_supplier_id_b847d371 ON public.api_originsupplier USING btree (linked_supplier_id);


--
-- Name: api_originsupplier_name_6ce2ac6d; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_originsupplier_name_6ce2ac6d ON public.api_originsupplier USING btree (name);


--
-- Name: api_originsupplier_name_6ce2ac6d_like; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_originsupplier_name_6ce2ac6d_like ON public.api_originsupplier USING btree (name varchar_pattern_ops);


--
-- Name: api_originsupplier_supplier_code_f69cfed5_like; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_originsupplier_supplier_code_f69cfed5_like ON public.api_originsupplier USING btree (supplier_code varchar_pattern_ops);


--
-- Name: api_packagingunit_name_9ae3acda_like; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_packagingunit_name_9ae3acda_like ON public.api_packagingunit USING btree (name varchar_pattern_ops);


--
-- Name: api_payment_customer_id_477a0340; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_payment_customer_id_477a0340 ON public.api_payment USING btree (customer_id);


--
-- Name: api_payment_handover_id_4fb32865; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_payment_handover_id_4fb32865 ON public.api_payment USING btree (handover_id);


--
-- Name: api_payment_idempotency_key_7d8c2c61_like; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_payment_idempotency_key_7d8c2c61_like ON public.api_payment USING btree (idempotency_key varchar_pattern_ops);


--
-- Name: api_payment_payment_number_bf0ec379_like; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_payment_payment_number_bf0ec379_like ON public.api_payment USING btree (payment_number varchar_pattern_ops);


--
-- Name: api_payment_received_by_id_0b9f77ca; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_payment_received_by_id_0b9f77ca ON public.api_payment USING btree (received_by_id);


--
-- Name: api_payment_status_43a68fb4; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_payment_status_43a68fb4 ON public.api_payment USING btree (status);


--
-- Name: api_payment_status_43a68fb4_like; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_payment_status_43a68fb4_like ON public.api_payment USING btree (status varchar_pattern_ops);


--
-- Name: api_paymentallocation_invoice_id_22ec75ef; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_paymentallocation_invoice_id_22ec75ef ON public.api_paymentallocation USING btree (invoice_id);


--
-- Name: api_paymentallocation_payment_id_c48f5bf2; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_paymentallocation_payment_id_c48f5bf2 ON public.api_paymentallocation USING btree (payment_id);


--
-- Name: api_product_default_packaging_unit_id_2790d9db; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_product_default_packaging_unit_id_2790d9db ON public.api_product USING btree (default_packaging_unit_id);


--
-- Name: api_product_name_a08b36ca; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_product_name_a08b36ca ON public.api_product USING btree (name);


--
-- Name: api_product_name_a08b36ca_like; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_product_name_a08b36ca_like ON public.api_product USING btree (name varchar_pattern_ops);


--
-- Name: api_product_product_code_4f10bb8a_like; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_product_product_code_4f10bb8a_like ON public.api_product USING btree (product_code varchar_pattern_ops);


--
-- Name: api_productionbatch_created_at_c3ab35d7; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_productionbatch_created_at_c3ab35d7 ON public.api_productionbatch USING btree (created_at);


--
-- Name: api_productionbatch_created_by_id_c4854e1a; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_productionbatch_created_by_id_c4854e1a ON public.api_productionbatch USING btree (created_by_id);


--
-- Name: api_productionbatch_idempotency_key_0a45f0a8_like; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_productionbatch_idempotency_key_0a45f0a8_like ON public.api_productionbatch USING btree (idempotency_key varchar_pattern_ops);


--
-- Name: api_productionbatch_packaging_unit_id_603af4cc; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_productionbatch_packaging_unit_id_603af4cc ON public.api_productionbatch USING btree (packaging_unit_id);


--
-- Name: api_productionbatch_product_id_36793234; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_productionbatch_product_id_36793234 ON public.api_productionbatch USING btree (product_id);


--
-- Name: api_productionbatch_production_date_08ccf29e; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_productionbatch_production_date_08ccf29e ON public.api_productionbatch USING btree (production_date);


--
-- Name: api_productionbatch_production_number_85fa1c0f_like; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_productionbatch_production_number_85fa1c0f_like ON public.api_productionbatch USING btree (production_number varchar_pattern_ops);


--
-- Name: api_productionbatch_reversed_by_id_029bea7f; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_productionbatch_reversed_by_id_029bea7f ON public.api_productionbatch USING btree (reversed_by_id);


--
-- Name: api_productionbatch_status_d52a9ba3; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_productionbatch_status_d52a9ba3 ON public.api_productionbatch USING btree (status);


--
-- Name: api_productionbatch_status_d52a9ba3_like; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_productionbatch_status_d52a9ba3_like ON public.api_productionbatch USING btree (status varchar_pattern_ops);


--
-- Name: api_productionbatch_warehouse_id_0f17dad5; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_productionbatch_warehouse_id_0f17dad5 ON public.api_productionbatch USING btree (warehouse_id);


--
-- Name: api_productionconsumption_country_of_origin_id_c7ff3293; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_productionconsumption_country_of_origin_id_c7ff3293 ON public.api_productionconsumption USING btree (country_of_origin_id);


--
-- Name: api_productionconsumption_is_reversed_14ce7ef9; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_productionconsumption_is_reversed_14ce7ef9 ON public.api_productionconsumption USING btree (is_reversed);


--
-- Name: api_productionconsumption_origin_supplier_id_21147227; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_productionconsumption_origin_supplier_id_21147227 ON public.api_productionconsumption USING btree (origin_supplier_id);


--
-- Name: api_productionconsumption_production_batch_id_709ee9de; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_productionconsumption_production_batch_id_709ee9de ON public.api_productionconsumption USING btree (production_batch_id);


--
-- Name: api_productionconsumption_raw_batch_reference_9e53aa42; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_productionconsumption_raw_batch_reference_9e53aa42 ON public.api_productionconsumption USING btree (raw_batch_reference);


--
-- Name: api_productionconsumption_raw_batch_reference_9e53aa42_like; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_productionconsumption_raw_batch_reference_9e53aa42_like ON public.api_productionconsumption USING btree (raw_batch_reference varchar_pattern_ops);


--
-- Name: api_productionconsumption_source_receipt_id_b8697326; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_productionconsumption_source_receipt_id_b8697326 ON public.api_productionconsumption USING btree (source_receipt_id);


--
-- Name: api_productprice_packaging_unit_id_35b74774; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_productprice_packaging_unit_id_35b74774 ON public.api_productprice USING btree (packaging_unit_id);


--
-- Name: api_productprice_product_id_3ebbd803; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_productprice_product_id_3ebbd803 ON public.api_productprice USING btree (product_id);


--
-- Name: api_purchaseorder_approved_by_id_146abc28; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_purchaseorder_approved_by_id_146abc28 ON public.api_purchaseorder USING btree (approved_by_id);


--
-- Name: api_purchaseorder_cancelled_by_id_17773813; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_purchaseorder_cancelled_by_id_17773813 ON public.api_purchaseorder USING btree (cancelled_by_id);


--
-- Name: api_purchaseorder_created_by_id_9e44a396; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_purchaseorder_created_by_id_9e44a396 ON public.api_purchaseorder USING btree (created_by_id);


--
-- Name: api_purchaseorder_po_number_3c7b172e_like; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_purchaseorder_po_number_3c7b172e_like ON public.api_purchaseorder USING btree (po_number varchar_pattern_ops);


--
-- Name: api_purchaseorder_rejected_by_id_788d60e3; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_purchaseorder_rejected_by_id_788d60e3 ON public.api_purchaseorder USING btree (rejected_by_id);


--
-- Name: api_purchaseorder_status_cb389886; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_purchaseorder_status_cb389886 ON public.api_purchaseorder USING btree (status);


--
-- Name: api_purchaseorder_status_cb389886_like; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_purchaseorder_status_cb389886_like ON public.api_purchaseorder USING btree (status varchar_pattern_ops);


--
-- Name: api_purchaseorder_submitted_by_id_de0a3239; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_purchaseorder_submitted_by_id_de0a3239 ON public.api_purchaseorder USING btree (submitted_by_id);


--
-- Name: api_purchaseorder_supplier_id_910d3a1d; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_purchaseorder_supplier_id_910d3a1d ON public.api_purchaseorder USING btree (supplier_id);


--
-- Name: api_purchaseorder_warehouse_id_74fe9747; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_purchaseorder_warehouse_id_74fe9747 ON public.api_purchaseorder USING btree (warehouse_id);


--
-- Name: api_purchaseorderitem_packaging_unit_id_cf831b14; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_purchaseorderitem_packaging_unit_id_cf831b14 ON public.api_purchaseorderitem USING btree (packaging_unit_id);


--
-- Name: api_purchaseorderitem_product_id_f7b482dc; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_purchaseorderitem_product_id_f7b482dc ON public.api_purchaseorderitem USING btree (product_id);


--
-- Name: api_purchaseorderitem_purchase_order_id_c63069a9; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_purchaseorderitem_purchase_order_id_c63069a9 ON public.api_purchaseorderitem USING btree (purchase_order_id);


--
-- Name: api_salesorder_approved_by_id_a3420a01; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_salesorder_approved_by_id_a3420a01 ON public.api_salesorder USING btree (approved_by_id);


--
-- Name: api_salesorder_created_by_id_b660a2fe; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_salesorder_created_by_id_b660a2fe ON public.api_salesorder USING btree (created_by_id);


--
-- Name: api_salesorder_customer_id_f3a75dd2; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_salesorder_customer_id_f3a75dd2 ON public.api_salesorder USING btree (customer_id);


--
-- Name: api_salesorder_idempotency_key_eb016db0_like; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_salesorder_idempotency_key_eb016db0_like ON public.api_salesorder USING btree (idempotency_key varchar_pattern_ops);


--
-- Name: api_salesorder_order_number_f86aabd2_like; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_salesorder_order_number_f86aabd2_like ON public.api_salesorder USING btree (order_number varchar_pattern_ops);


--
-- Name: api_salesorder_salesman_id_771e9668; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_salesorder_salesman_id_771e9668 ON public.api_salesorder USING btree (salesman_id);


--
-- Name: api_salesorder_status_3e98d1ec; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_salesorder_status_3e98d1ec ON public.api_salesorder USING btree (status);


--
-- Name: api_salesorder_status_3e98d1ec_like; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_salesorder_status_3e98d1ec_like ON public.api_salesorder USING btree (status varchar_pattern_ops);


--
-- Name: api_salesorderitem_order_id_025e0791; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_salesorderitem_order_id_025e0791 ON public.api_salesorderitem USING btree (order_id);


--
-- Name: api_salesorderitem_packaging_unit_id_af286e2d; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_salesorderitem_packaging_unit_id_af286e2d ON public.api_salesorderitem USING btree (packaging_unit_id);


--
-- Name: api_salesorderitem_product_id_bcf54c8d; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_salesorderitem_product_id_bcf54c8d ON public.api_salesorderitem USING btree (product_id);


--
-- Name: api_stockbatch_batch_number_68882d87; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_stockbatch_batch_number_68882d87 ON public.api_stockbatch USING btree (batch_number);


--
-- Name: api_stockbatch_batch_number_68882d87_like; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_stockbatch_batch_number_68882d87_like ON public.api_stockbatch USING btree (batch_number varchar_pattern_ops);


--
-- Name: api_stockbatch_country_of_origin_id_3356b4e9; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_stockbatch_country_of_origin_id_3356b4e9 ON public.api_stockbatch USING btree (country_of_origin_id);


--
-- Name: api_stockbatch_origin_supplier_id_e7e4da97; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_stockbatch_origin_supplier_id_e7e4da97 ON public.api_stockbatch USING btree (origin_supplier_id);


--
-- Name: api_stockbatch_product_id_b4634d69; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_stockbatch_product_id_b4634d69 ON public.api_stockbatch USING btree (product_id);


--
-- Name: api_stockbatch_production_batch_id_7b48c3be; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_stockbatch_production_batch_id_7b48c3be ON public.api_stockbatch USING btree (production_batch_id);


--
-- Name: api_stockbatch_source_receipt_id_1281c934; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_stockbatch_source_receipt_id_1281c934 ON public.api_stockbatch USING btree (source_receipt_id);


--
-- Name: api_stockbatch_warehouse_id_73bcae18; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_stockbatch_warehouse_id_73bcae18 ON public.api_stockbatch USING btree (warehouse_id);


--
-- Name: api_stocklocation_name_b83bca8b; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_stocklocation_name_b83bca8b ON public.api_stocklocation USING btree (name);


--
-- Name: api_stocklocation_name_b83bca8b_like; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_stocklocation_name_b83bca8b_like ON public.api_stocklocation USING btree (name varchar_pattern_ops);


--
-- Name: api_stockmovement_batch_id_4cf5652f; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_stockmovement_batch_id_4cf5652f ON public.api_stockmovement USING btree (batch_id);


--
-- Name: api_stockmovement_cancelled_by_id_cc41c17e; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_stockmovement_cancelled_by_id_cc41c17e ON public.api_stockmovement USING btree (cancelled_by_id);


--
-- Name: api_stockmovement_created_at_8e35432b; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_stockmovement_created_at_8e35432b ON public.api_stockmovement USING btree (created_at);


--
-- Name: api_stockmovement_created_by_id_9ef31483; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_stockmovement_created_by_id_9ef31483 ON public.api_stockmovement USING btree (created_by_id);


--
-- Name: api_stockmovement_destination_location_id_94f78684; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_stockmovement_destination_location_id_94f78684 ON public.api_stockmovement USING btree (destination_location_id);


--
-- Name: api_stockmovement_idempotency_key_5f6c5334_like; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_stockmovement_idempotency_key_5f6c5334_like ON public.api_stockmovement USING btree (idempotency_key varchar_pattern_ops);


--
-- Name: api_stockmovement_is_reversed_ebc2af11; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_stockmovement_is_reversed_ebc2af11 ON public.api_stockmovement USING btree (is_reversed);


--
-- Name: api_stockmovement_movement_date_175a9bc0; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_stockmovement_movement_date_175a9bc0 ON public.api_stockmovement USING btree (movement_date);


--
-- Name: api_stockmovement_packaging_unit_id_4540723f; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_stockmovement_packaging_unit_id_4540723f ON public.api_stockmovement USING btree (packaging_unit_id);


--
-- Name: api_stockmovement_product_id_86957177; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_stockmovement_product_id_86957177 ON public.api_stockmovement USING btree (product_id);


--
-- Name: api_stockmovement_production_batch_id_8975dc6f; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_stockmovement_production_batch_id_8975dc6f ON public.api_stockmovement USING btree (production_batch_id);


--
-- Name: api_stockmovement_reference_number_17e06ed8; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_stockmovement_reference_number_17e06ed8 ON public.api_stockmovement USING btree (reference_number);


--
-- Name: api_stockmovement_reference_number_17e06ed8_like; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_stockmovement_reference_number_17e06ed8_like ON public.api_stockmovement USING btree (reference_number varchar_pattern_ops);


--
-- Name: api_stockmovement_reversed_by_movement_id_a0c3c447; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_stockmovement_reversed_by_movement_id_a0c3c447 ON public.api_stockmovement USING btree (reversed_by_movement_id);


--
-- Name: api_stockmovement_source_location_id_8b3f0607; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_stockmovement_source_location_id_8b3f0607 ON public.api_stockmovement USING btree (source_location_id);


--
-- Name: api_stockreturnrequest_batch_id_b989fcef; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_stockreturnrequest_batch_id_b989fcef ON public.api_stockreturnrequest USING btree (batch_id);


--
-- Name: api_stockreturnrequest_confirmed_by_id_c92004e2; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_stockreturnrequest_confirmed_by_id_c92004e2 ON public.api_stockreturnrequest USING btree (confirmed_by_id);


--
-- Name: api_stockreturnrequest_created_by_id_cb611c76; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_stockreturnrequest_created_by_id_cb611c76 ON public.api_stockreturnrequest USING btree (created_by_id);


--
-- Name: api_stockreturnrequest_movement_id_49b4584f; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_stockreturnrequest_movement_id_49b4584f ON public.api_stockreturnrequest USING btree (movement_id);


--
-- Name: api_stockreturnrequest_packaging_unit_id_33000387; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_stockreturnrequest_packaging_unit_id_33000387 ON public.api_stockreturnrequest USING btree (packaging_unit_id);


--
-- Name: api_stockreturnrequest_product_id_3d3ba849; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_stockreturnrequest_product_id_3d3ba849 ON public.api_stockreturnrequest USING btree (product_id);


--
-- Name: api_stockreturnrequest_salesman_id_7d98736e; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_stockreturnrequest_salesman_id_7d98736e ON public.api_stockreturnrequest USING btree (salesman_id);


--
-- Name: api_stockreturnrequest_status_1c168aa4; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_stockreturnrequest_status_1c168aa4 ON public.api_stockreturnrequest USING btree (status);


--
-- Name: api_stockreturnrequest_status_1c168aa4_like; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_stockreturnrequest_status_1c168aa4_like ON public.api_stockreturnrequest USING btree (status varchar_pattern_ops);


--
-- Name: api_stockreturnrequest_warehouse_id_b4e20666; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_stockreturnrequest_warehouse_id_b4e20666 ON public.api_stockreturnrequest USING btree (warehouse_id);


--
-- Name: api_supplier_name_e6c85075; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_supplier_name_e6c85075 ON public.api_supplier USING btree (name);


--
-- Name: api_supplier_name_e6c85075_like; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_supplier_name_e6c85075_like ON public.api_supplier USING btree (name varchar_pattern_ops);


--
-- Name: api_supplier_supplier_code_c1b64fd3_like; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_supplier_supplier_code_c1b64fd3_like ON public.api_supplier USING btree (supplier_code varchar_pattern_ops);


--
-- Name: api_supplier_supplier_type_ec45e647; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_supplier_supplier_type_ec45e647 ON public.api_supplier USING btree (supplier_type);


--
-- Name: api_supplier_supplier_type_ec45e647_like; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_supplier_supplier_type_ec45e647_like ON public.api_supplier USING btree (supplier_type varchar_pattern_ops);


--
-- Name: api_user_email_9ef5afa6_like; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_user_email_9ef5afa6_like ON public.api_user USING btree (email varchar_pattern_ops);


--
-- Name: api_user_groups_group_id_3af85785; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_user_groups_group_id_3af85785 ON public.api_user_groups USING btree (group_id);


--
-- Name: api_user_groups_user_id_a5ff39fa; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_user_groups_user_id_a5ff39fa ON public.api_user_groups USING btree (user_id);


--
-- Name: api_user_user_permissions_permission_id_305b7fea; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_user_user_permissions_permission_id_305b7fea ON public.api_user_user_permissions USING btree (permission_id);


--
-- Name: api_user_user_permissions_user_id_f3945d65; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_user_user_permissions_user_id_f3945d65 ON public.api_user_user_permissions USING btree (user_id);


--
-- Name: api_warehouse_name_fe2314db_like; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX api_warehouse_name_fe2314db_like ON public.api_warehouse USING btree (name varchar_pattern_ops);


--
-- Name: auth_group_name_a6ea08ec_like; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX auth_group_name_a6ea08ec_like ON public.auth_group USING btree (name varchar_pattern_ops);


--
-- Name: auth_group_permissions_group_id_b120cbf9; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX auth_group_permissions_group_id_b120cbf9 ON public.auth_group_permissions USING btree (group_id);


--
-- Name: auth_group_permissions_permission_id_84c5c92e; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX auth_group_permissions_permission_id_84c5c92e ON public.auth_group_permissions USING btree (permission_id);


--
-- Name: auth_permission_content_type_id_2f476e4b; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX auth_permission_content_type_id_2f476e4b ON public.auth_permission USING btree (content_type_id);


--
-- Name: django_admin_log_content_type_id_c4bce8eb; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX django_admin_log_content_type_id_c4bce8eb ON public.django_admin_log USING btree (content_type_id);


--
-- Name: django_admin_log_user_id_c564eba6; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX django_admin_log_user_id_c564eba6 ON public.django_admin_log USING btree (user_id);


--
-- Name: django_session_expire_date_a5c62663; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX django_session_expire_date_a5c62663 ON public.django_session USING btree (expire_date);


--
-- Name: django_session_session_key_c0390e0f_like; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX django_session_session_key_c0390e0f_like ON public.django_session USING btree (session_key varchar_pattern_ops);


--
-- Name: token_blacklist_outstandingtoken_jti_hex_d9bdf6f7_like; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX token_blacklist_outstandingtoken_jti_hex_d9bdf6f7_like ON public.token_blacklist_outstandingtoken USING btree (jti varchar_pattern_ops);


--
-- Name: token_blacklist_outstandingtoken_user_id_83bc629a; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX token_blacklist_outstandingtoken_user_id_83bc629a ON public.token_blacklist_outstandingtoken USING btree (user_id);


--
-- Name: uniq_active_origin_receipt_supplier_batch; Type: INDEX; Schema: public; Owner: postgres
--

CREATE UNIQUE INDEX uniq_active_origin_receipt_supplier_batch ON public.api_originstockreceipt USING btree (supplier_id, batch_reference) WHERE (NOT is_reversed);


--
-- Name: uniq_origin_brand_product_code_ci; Type: INDEX; Schema: public; Owner: postgres
--

CREATE UNIQUE INDEX uniq_origin_brand_product_code_ci ON public.api_originbrandproduct USING btree (lower((code)::text)) WHERE (NOT ((code)::text = ''::text));


--
-- Name: uniq_origin_brand_product_name_ci; Type: INDEX; Schema: public; Owner: postgres
--

CREATE UNIQUE INDEX uniq_origin_brand_product_name_ci ON public.api_originbrandproduct USING btree (lower((name)::text));


--
-- Name: uniq_origin_country_code_ci; Type: INDEX; Schema: public; Owner: postgres
--

CREATE UNIQUE INDEX uniq_origin_country_code_ci ON public.api_countryoforigin USING btree (lower((code)::text)) WHERE (NOT ((code)::text = ''::text));


--
-- Name: uniq_origin_country_name_ci; Type: INDEX; Schema: public; Owner: postgres
--

CREATE UNIQUE INDEX uniq_origin_country_name_ci ON public.api_countryoforigin USING btree (lower((name)::text));


--
-- Name: uniq_origin_egg_grade_code_ci; Type: INDEX; Schema: public; Owner: postgres
--

CREATE UNIQUE INDEX uniq_origin_egg_grade_code_ci ON public.api_originegggrade USING btree (lower((code)::text)) WHERE (NOT ((code)::text = ''::text));


--
-- Name: uniq_origin_egg_grade_name_ci; Type: INDEX; Schema: public; Owner: postgres
--

CREATE UNIQUE INDEX uniq_origin_egg_grade_name_ci ON public.api_originegggrade USING btree (lower((name)::text));


--
-- Name: uniq_origin_packaging_unit_name_ci; Type: INDEX; Schema: public; Owner: postgres
--

CREATE UNIQUE INDEX uniq_origin_packaging_unit_name_ci ON public.api_originpackagingunit USING btree (lower((name)::text));


--
-- Name: uniq_origin_supplier_name_ci; Type: INDEX; Schema: public; Owner: postgres
--

CREATE UNIQUE INDEX uniq_origin_supplier_name_ci ON public.api_originsupplier USING btree (lower((name)::text));


--
-- Name: api_bill api_bill_created_by_id_ffc4e3d3_fk_api_user_id; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_bill
    ADD CONSTRAINT api_bill_created_by_id_ffc4e3d3_fk_api_user_id FOREIGN KEY (created_by_id) REFERENCES public.api_user(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_bill api_bill_goods_receipt_id_844e53b9_fk_api_goodsreceiptnote_id; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_bill
    ADD CONSTRAINT api_bill_goods_receipt_id_844e53b9_fk_api_goodsreceiptnote_id FOREIGN KEY (goods_receipt_id) REFERENCES public.api_goodsreceiptnote(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_bill api_bill_purchase_order_id_9f557084_fk_api_purchaseorder_id; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_bill
    ADD CONSTRAINT api_bill_purchase_order_id_9f557084_fk_api_purchaseorder_id FOREIGN KEY (purchase_order_id) REFERENCES public.api_purchaseorder(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_bill api_bill_supplier_id_2cb9c326_fk_api_supplier_id; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_bill
    ADD CONSTRAINT api_bill_supplier_id_2cb9c326_fk_api_supplier_id FOREIGN KEY (supplier_id) REFERENCES public.api_supplier(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_billpayment api_billpayment_bill_id_1f8ea96c_fk_api_bill_id; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_billpayment
    ADD CONSTRAINT api_billpayment_bill_id_1f8ea96c_fk_api_bill_id FOREIGN KEY (bill_id) REFERENCES public.api_bill(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_billpayment api_billpayment_paid_by_id_2b5cea47_fk_api_user_id; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_billpayment
    ADD CONSTRAINT api_billpayment_paid_by_id_2b5cea47_fk_api_user_id FOREIGN KEY (paid_by_id) REFERENCES public.api_user(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_cashhandover api_cashhandover_received_by_id_43192666_fk_api_user_id; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_cashhandover
    ADD CONSTRAINT api_cashhandover_received_by_id_43192666_fk_api_user_id FOREIGN KEY (received_by_id) REFERENCES public.api_user(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_cashhandover api_cashhandover_salesman_id_0fb70ee5_fk_api_user_id; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_cashhandover
    ADD CONSTRAINT api_cashhandover_salesman_id_0fb70ee5_fk_api_user_id FOREIGN KEY (salesman_id) REFERENCES public.api_user(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_companytaxprofile api_companytaxprofile_updated_by_id_2ef7e3d2_fk_api_user_id; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_companytaxprofile
    ADD CONSTRAINT api_companytaxprofile_updated_by_id_2ef7e3d2_fk_api_user_id FOREIGN KEY (updated_by_id) REFERENCES public.api_user(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_countryoforigin api_countryoforigin_created_by_id_7bcdc12b_fk_api_user_id; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_countryoforigin
    ADD CONSTRAINT api_countryoforigin_created_by_id_7bcdc12b_fk_api_user_id FOREIGN KEY (created_by_id) REFERENCES public.api_user(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_customer api_customer_assigned_salesman_id_c5ca300b_fk_api_user_id; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_customer
    ADD CONSTRAINT api_customer_assigned_salesman_id_c5ca300b_fk_api_user_id FOREIGN KEY (assigned_salesman_id) REFERENCES public.api_user(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_dailyclosing api_dailyclosing_reviewed_by_id_88d2d576_fk_api_user_id; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_dailyclosing
    ADD CONSTRAINT api_dailyclosing_reviewed_by_id_88d2d576_fk_api_user_id FOREIGN KEY (reviewed_by_id) REFERENCES public.api_user(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_dailyclosing api_dailyclosing_salesman_id_1e73e213_fk_api_user_id; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_dailyclosing
    ADD CONSTRAINT api_dailyclosing_salesman_id_1e73e213_fk_api_user_id FOREIGN KEY (salesman_id) REFERENCES public.api_user(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_dailyclosingstockitem api_dailyclosingstoc_daily_closing_id_4682d98c_fk_api_daily; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_dailyclosingstockitem
    ADD CONSTRAINT api_dailyclosingstoc_daily_closing_id_4682d98c_fk_api_daily FOREIGN KEY (daily_closing_id) REFERENCES public.api_dailyclosing(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_dailyclosingstockitem api_dailyclosingstockitem_product_id_e097f870_fk_api_product_id; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_dailyclosingstockitem
    ADD CONSTRAINT api_dailyclosingstockitem_product_id_e097f870_fk_api_product_id FOREIGN KEY (product_id) REFERENCES public.api_product(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_damagerecord api_damagerecord_batch_id_9624b7e8_fk_api_stockbatch_id; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_damagerecord
    ADD CONSTRAINT api_damagerecord_batch_id_9624b7e8_fk_api_stockbatch_id FOREIGN KEY (batch_id) REFERENCES public.api_stockbatch(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_damagerecord api_damagerecord_location_id_061bb5bf_fk_api_stocklocation_id; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_damagerecord
    ADD CONSTRAINT api_damagerecord_location_id_061bb5bf_fk_api_stocklocation_id FOREIGN KEY (location_id) REFERENCES public.api_stocklocation(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_damagerecord api_damagerecord_movement_id_1ab1c828_fk_api_stockmovement_id; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_damagerecord
    ADD CONSTRAINT api_damagerecord_movement_id_1ab1c828_fk_api_stockmovement_id FOREIGN KEY (movement_id) REFERENCES public.api_stockmovement(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_damagerecord api_damagerecord_packaging_unit_id_1f1da5c8_fk_api_packa; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_damagerecord
    ADD CONSTRAINT api_damagerecord_packaging_unit_id_1f1da5c8_fk_api_packa FOREIGN KEY (packaging_unit_id) REFERENCES public.api_packagingunit(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_damagerecord api_damagerecord_product_id_fdeb7d44_fk_api_product_id; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_damagerecord
    ADD CONSTRAINT api_damagerecord_product_id_fdeb7d44_fk_api_product_id FOREIGN KEY (product_id) REFERENCES public.api_product(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_damagerecord api_damagerecord_reported_by_id_8925d243_fk_api_user_id; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_damagerecord
    ADD CONSTRAINT api_damagerecord_reported_by_id_8925d243_fk_api_user_id FOREIGN KEY (reported_by_id) REFERENCES public.api_user(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_delivery api_delivery_delivered_by_id_476d6f0f_fk_api_user_id; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_delivery
    ADD CONSTRAINT api_delivery_delivered_by_id_476d6f0f_fk_api_user_id FOREIGN KEY (delivered_by_id) REFERENCES public.api_user(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_delivery api_delivery_order_id_12f4315f_fk_api_salesorder_id; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_delivery
    ADD CONSTRAINT api_delivery_order_id_12f4315f_fk_api_salesorder_id FOREIGN KEY (order_id) REFERENCES public.api_salesorder(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_delivery api_delivery_salesman_id_890f56b6_fk_api_user_id; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_delivery
    ADD CONSTRAINT api_delivery_salesman_id_890f56b6_fk_api_user_id FOREIGN KEY (salesman_id) REFERENCES public.api_user(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_delivery api_delivery_warehouse_id_dcd09927_fk_api_warehouse_id; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_delivery
    ADD CONSTRAINT api_delivery_warehouse_id_dcd09927_fk_api_warehouse_id FOREIGN KEY (warehouse_id) REFERENCES public.api_warehouse(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_deliveryitem api_deliveryitem_delivery_id_9e8b8b10_fk_api_delivery_id; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_deliveryitem
    ADD CONSTRAINT api_deliveryitem_delivery_id_9e8b8b10_fk_api_delivery_id FOREIGN KEY (delivery_id) REFERENCES public.api_delivery(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_deliveryitem api_deliveryitem_movement_id_4a1d89ff_fk_api_stockmovement_id; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_deliveryitem
    ADD CONSTRAINT api_deliveryitem_movement_id_4a1d89ff_fk_api_stockmovement_id FOREIGN KEY (movement_id) REFERENCES public.api_stockmovement(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_deliveryitem api_deliveryitem_order_item_id_857d49ed_fk_api_sales; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_deliveryitem
    ADD CONSTRAINT api_deliveryitem_order_item_id_857d49ed_fk_api_sales FOREIGN KEY (order_item_id) REFERENCES public.api_salesorderitem(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_expense api_expense_approved_by_id_3a983704_fk_api_user_id; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_expense
    ADD CONSTRAINT api_expense_approved_by_id_3a983704_fk_api_user_id FOREIGN KEY (approved_by_id) REFERENCES public.api_user(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_expense api_expense_recorded_by_id_3f77b9f0_fk_api_user_id; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_expense
    ADD CONSTRAINT api_expense_recorded_by_id_3f77b9f0_fk_api_user_id FOREIGN KEY (recorded_by_id) REFERENCES public.api_user(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_goodsreceiptitem api_goodsreceiptitem_goods_receipt_id_0fc065bc_fk_api_goods; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_goodsreceiptitem
    ADD CONSTRAINT api_goodsreceiptitem_goods_receipt_id_0fc065bc_fk_api_goods FOREIGN KEY (goods_receipt_id) REFERENCES public.api_goodsreceiptnote(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_goodsreceiptitem api_goodsreceiptitem_packaging_unit_id_0a2e2018_fk_api_packa; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_goodsreceiptitem
    ADD CONSTRAINT api_goodsreceiptitem_packaging_unit_id_0a2e2018_fk_api_packa FOREIGN KEY (packaging_unit_id) REFERENCES public.api_packagingunit(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_goodsreceiptitem api_goodsreceiptitem_product_id_cddd9191_fk_api_product_id; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_goodsreceiptitem
    ADD CONSTRAINT api_goodsreceiptitem_product_id_cddd9191_fk_api_product_id FOREIGN KEY (product_id) REFERENCES public.api_product(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_goodsreceiptitem api_goodsreceiptitem_purchase_order_item__518cb036_fk_api_purch; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_goodsreceiptitem
    ADD CONSTRAINT api_goodsreceiptitem_purchase_order_item__518cb036_fk_api_purch FOREIGN KEY (purchase_order_item_id) REFERENCES public.api_purchaseorderitem(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_goodsreceiptitem api_goodsreceiptitem_stock_movement_id_74898d43_fk_api_stock; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_goodsreceiptitem
    ADD CONSTRAINT api_goodsreceiptitem_stock_movement_id_74898d43_fk_api_stock FOREIGN KEY (stock_movement_id) REFERENCES public.api_stockmovement(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_goodsreceiptnote api_goodsreceiptnote_purchase_order_id_2596506e_fk_api_purch; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_goodsreceiptnote
    ADD CONSTRAINT api_goodsreceiptnote_purchase_order_id_2596506e_fk_api_purch FOREIGN KEY (purchase_order_id) REFERENCES public.api_purchaseorder(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_goodsreceiptnote api_goodsreceiptnote_received_by_id_672d8822_fk_api_user_id; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_goodsreceiptnote
    ADD CONSTRAINT api_goodsreceiptnote_received_by_id_672d8822_fk_api_user_id FOREIGN KEY (received_by_id) REFERENCES public.api_user(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_goodsreceiptnote api_goodsreceiptnote_supplier_id_7ed88d77_fk_api_supplier_id; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_goodsreceiptnote
    ADD CONSTRAINT api_goodsreceiptnote_supplier_id_7ed88d77_fk_api_supplier_id FOREIGN KEY (supplier_id) REFERENCES public.api_supplier(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_goodsreceiptnote api_goodsreceiptnote_warehouse_id_c72e6762_fk_api_warehouse_id; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_goodsreceiptnote
    ADD CONSTRAINT api_goodsreceiptnote_warehouse_id_c72e6762_fk_api_warehouse_id FOREIGN KEY (warehouse_id) REFERENCES public.api_warehouse(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_invoice api_invoice_created_by_id_2da52342_fk_api_user_id; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_invoice
    ADD CONSTRAINT api_invoice_created_by_id_2da52342_fk_api_user_id FOREIGN KEY (created_by_id) REFERENCES public.api_user(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_invoice api_invoice_customer_id_8ce28caf_fk_api_customer_id; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_invoice
    ADD CONSTRAINT api_invoice_customer_id_8ce28caf_fk_api_customer_id FOREIGN KEY (customer_id) REFERENCES public.api_customer(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_invoice api_invoice_delivery_id_c7b27613_fk_api_delivery_id; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_invoice
    ADD CONSTRAINT api_invoice_delivery_id_c7b27613_fk_api_delivery_id FOREIGN KEY (delivery_id) REFERENCES public.api_delivery(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_invoice api_invoice_sales_order_id_e28d3d32_fk_api_salesorder_id; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_invoice
    ADD CONSTRAINT api_invoice_sales_order_id_e28d3d32_fk_api_salesorder_id FOREIGN KEY (sales_order_id) REFERENCES public.api_salesorder(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_invoice api_invoice_stock_salesman_id_75d8bee4_fk_api_user_id; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_invoice
    ADD CONSTRAINT api_invoice_stock_salesman_id_75d8bee4_fk_api_user_id FOREIGN KEY (stock_salesman_id) REFERENCES public.api_user(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_invoice api_invoice_stock_warehouse_id_8ca862df_fk_api_warehouse_id; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_invoice
    ADD CONSTRAINT api_invoice_stock_warehouse_id_8ca862df_fk_api_warehouse_id FOREIGN KEY (stock_warehouse_id) REFERENCES public.api_warehouse(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_invoice api_invoice_updated_by_id_10f7b5c3_fk_api_user_id; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_invoice
    ADD CONSTRAINT api_invoice_updated_by_id_10f7b5c3_fk_api_user_id FOREIGN KEY (updated_by_id) REFERENCES public.api_user(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_invoiceauditlog api_invoiceauditlog_actor_id_1fa2921c_fk_api_user_id; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_invoiceauditlog
    ADD CONSTRAINT api_invoiceauditlog_actor_id_1fa2921c_fk_api_user_id FOREIGN KEY (actor_id) REFERENCES public.api_user(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_invoiceauditlog api_invoiceauditlog_invoice_id_145c146a_fk_api_invoice_id; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_invoiceauditlog
    ADD CONSTRAINT api_invoiceauditlog_invoice_id_145c146a_fk_api_invoice_id FOREIGN KEY (invoice_id) REFERENCES public.api_invoice(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_invoiceitem api_invoiceitem_country_of_origin_id_334c2122_fk_api_count; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_invoiceitem
    ADD CONSTRAINT api_invoiceitem_country_of_origin_id_334c2122_fk_api_count FOREIGN KEY (country_of_origin_id) REFERENCES public.api_countryoforigin(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_invoiceitem api_invoiceitem_invoice_id_cb47c3f8_fk_api_invoice_id; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_invoiceitem
    ADD CONSTRAINT api_invoiceitem_invoice_id_cb47c3f8_fk_api_invoice_id FOREIGN KEY (invoice_id) REFERENCES public.api_invoice(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_invoiceitem api_invoiceitem_packaging_unit_id_1ba8fcc1_fk_api_packa; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_invoiceitem
    ADD CONSTRAINT api_invoiceitem_packaging_unit_id_1ba8fcc1_fk_api_packa FOREIGN KEY (packaging_unit_id) REFERENCES public.api_packagingunit(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_invoiceitem api_invoiceitem_product_id_bb1d7f34_fk_api_product_id; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_invoiceitem
    ADD CONSTRAINT api_invoiceitem_product_id_bb1d7f34_fk_api_product_id FOREIGN KEY (product_id) REFERENCES public.api_product(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_invoiceitem api_invoiceitem_source_supplier_id_815d5784_fk_api_origi; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_invoiceitem
    ADD CONSTRAINT api_invoiceitem_source_supplier_id_815d5784_fk_api_origi FOREIGN KEY (source_supplier_id) REFERENCES public.api_originsupplier(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_invoiceitem api_invoiceitem_stock_batch_id_6474b152_fk_api_stockbatch_id; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_invoiceitem
    ADD CONSTRAINT api_invoiceitem_stock_batch_id_6474b152_fk_api_stockbatch_id FOREIGN KEY (stock_batch_id) REFERENCES public.api_stockbatch(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_originbrandproduct api_originbrandprodu_catalog_product_id_d0a02050_fk_api_produ; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_originbrandproduct
    ADD CONSTRAINT api_originbrandprodu_catalog_product_id_d0a02050_fk_api_produ FOREIGN KEY (catalog_product_id) REFERENCES public.api_product(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_originbrandproduct api_originbrandproduct_created_by_id_49fca3ed_fk_api_user_id; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_originbrandproduct
    ADD CONSTRAINT api_originbrandproduct_created_by_id_49fca3ed_fk_api_user_id FOREIGN KEY (created_by_id) REFERENCES public.api_user(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_originegggrade api_originegggrade_created_by_id_7adfc79f_fk_api_user_id; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_originegggrade
    ADD CONSTRAINT api_originegggrade_created_by_id_7adfc79f_fk_api_user_id FOREIGN KEY (created_by_id) REFERENCES public.api_user(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_originpackagingunit api_originpackagingunit_created_by_id_b01f1982_fk_api_user_id; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_originpackagingunit
    ADD CONSTRAINT api_originpackagingunit_created_by_id_b01f1982_fk_api_user_id FOREIGN KEY (created_by_id) REFERENCES public.api_user(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_originstockadjustment api_originstockadjus_adjusted_by_id_457fddd1_fk_api_user_; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_originstockadjustment
    ADD CONSTRAINT api_originstockadjus_adjusted_by_id_457fddd1_fk_api_user_ FOREIGN KEY (adjusted_by_id) REFERENCES public.api_user(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_originstockadjustment api_originstockadjus_receipt_id_7ee9f0fb_fk_api_origi; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_originstockadjustment
    ADD CONSTRAINT api_originstockadjus_receipt_id_7ee9f0fb_fk_api_origi FOREIGN KEY (receipt_id) REFERENCES public.api_originstockreceipt(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_originstockreceipt api_originstockrecei_brand_product_id_a4ae2e5c_fk_api_origi; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_originstockreceipt
    ADD CONSTRAINT api_originstockrecei_brand_product_id_a4ae2e5c_fk_api_origi FOREIGN KEY (brand_product_id) REFERENCES public.api_originbrandproduct(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_originstockreceipt api_originstockrecei_country_id_6638030b_fk_api_count; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_originstockreceipt
    ADD CONSTRAINT api_originstockrecei_country_id_6638030b_fk_api_count FOREIGN KEY (country_id) REFERENCES public.api_countryoforigin(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_originstockreceipt api_originstockrecei_egg_grade_id_e26812de_fk_api_origi; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_originstockreceipt
    ADD CONSTRAINT api_originstockrecei_egg_grade_id_e26812de_fk_api_origi FOREIGN KEY (egg_grade_id) REFERENCES public.api_originegggrade(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_originstockreceipt api_originstockrecei_packaging_unit_id_6b14e3b4_fk_api_origi; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_originstockreceipt
    ADD CONSTRAINT api_originstockrecei_packaging_unit_id_6b14e3b4_fk_api_origi FOREIGN KEY (packaging_unit_id) REFERENCES public.api_originpackagingunit(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_originstockreceipt api_originstockrecei_supplier_id_6725662b_fk_api_origi; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_originstockreceipt
    ADD CONSTRAINT api_originstockrecei_supplier_id_6725662b_fk_api_origi FOREIGN KEY (supplier_id) REFERENCES public.api_originsupplier(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_originstockreceipt api_originstockrecei_warehouse_id_a6aa9eb0_fk_api_wareh; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_originstockreceipt
    ADD CONSTRAINT api_originstockrecei_warehouse_id_a6aa9eb0_fk_api_wareh FOREIGN KEY (warehouse_id) REFERENCES public.api_warehouse(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_originstockreceipt api_originstockreceipt_created_by_id_851b5b3c_fk_api_user_id; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_originstockreceipt
    ADD CONSTRAINT api_originstockreceipt_created_by_id_851b5b3c_fk_api_user_id FOREIGN KEY (created_by_id) REFERENCES public.api_user(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_originstockreceipt api_originstockreceipt_reversed_by_id_45b7374e_fk_api_user_id; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_originstockreceipt
    ADD CONSTRAINT api_originstockreceipt_reversed_by_id_45b7374e_fk_api_user_id FOREIGN KEY (reversed_by_id) REFERENCES public.api_user(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_originsupplier api_originsupplier_country_id_13701b52_fk_api_count; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_originsupplier
    ADD CONSTRAINT api_originsupplier_country_id_13701b52_fk_api_count FOREIGN KEY (country_id) REFERENCES public.api_countryoforigin(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_originsupplier api_originsupplier_created_by_id_4ef0ccaf_fk_api_user_id; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_originsupplier
    ADD CONSTRAINT api_originsupplier_created_by_id_4ef0ccaf_fk_api_user_id FOREIGN KEY (created_by_id) REFERENCES public.api_user(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_originsupplier api_originsupplier_linked_supplier_id_b847d371_fk_api_suppl; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_originsupplier
    ADD CONSTRAINT api_originsupplier_linked_supplier_id_b847d371_fk_api_suppl FOREIGN KEY (linked_supplier_id) REFERENCES public.api_supplier(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_payment api_payment_customer_id_477a0340_fk_api_customer_id; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_payment
    ADD CONSTRAINT api_payment_customer_id_477a0340_fk_api_customer_id FOREIGN KEY (customer_id) REFERENCES public.api_customer(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_payment api_payment_handover_id_4fb32865_fk_api_cashhandover_id; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_payment
    ADD CONSTRAINT api_payment_handover_id_4fb32865_fk_api_cashhandover_id FOREIGN KEY (handover_id) REFERENCES public.api_cashhandover(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_payment api_payment_received_by_id_0b9f77ca_fk_api_user_id; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_payment
    ADD CONSTRAINT api_payment_received_by_id_0b9f77ca_fk_api_user_id FOREIGN KEY (received_by_id) REFERENCES public.api_user(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_paymentallocation api_paymentallocation_invoice_id_22ec75ef_fk_api_invoice_id; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_paymentallocation
    ADD CONSTRAINT api_paymentallocation_invoice_id_22ec75ef_fk_api_invoice_id FOREIGN KEY (invoice_id) REFERENCES public.api_invoice(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_paymentallocation api_paymentallocation_payment_id_c48f5bf2_fk_api_payment_id; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_paymentallocation
    ADD CONSTRAINT api_paymentallocation_payment_id_c48f5bf2_fk_api_payment_id FOREIGN KEY (payment_id) REFERENCES public.api_payment(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_product api_product_default_packaging_un_2790d9db_fk_api_packa; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_product
    ADD CONSTRAINT api_product_default_packaging_un_2790d9db_fk_api_packa FOREIGN KEY (default_packaging_unit_id) REFERENCES public.api_packagingunit(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_productionbatch api_productionbatch_created_by_id_c4854e1a_fk_api_user_id; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_productionbatch
    ADD CONSTRAINT api_productionbatch_created_by_id_c4854e1a_fk_api_user_id FOREIGN KEY (created_by_id) REFERENCES public.api_user(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_productionbatch api_productionbatch_packaging_unit_id_603af4cc_fk_api_packa; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_productionbatch
    ADD CONSTRAINT api_productionbatch_packaging_unit_id_603af4cc_fk_api_packa FOREIGN KEY (packaging_unit_id) REFERENCES public.api_packagingunit(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_productionbatch api_productionbatch_product_id_36793234_fk_api_product_id; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_productionbatch
    ADD CONSTRAINT api_productionbatch_product_id_36793234_fk_api_product_id FOREIGN KEY (product_id) REFERENCES public.api_product(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_productionbatch api_productionbatch_reversed_by_id_029bea7f_fk_api_user_id; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_productionbatch
    ADD CONSTRAINT api_productionbatch_reversed_by_id_029bea7f_fk_api_user_id FOREIGN KEY (reversed_by_id) REFERENCES public.api_user(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_productionbatch api_productionbatch_warehouse_id_0f17dad5_fk_api_warehouse_id; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_productionbatch
    ADD CONSTRAINT api_productionbatch_warehouse_id_0f17dad5_fk_api_warehouse_id FOREIGN KEY (warehouse_id) REFERENCES public.api_warehouse(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_productionconsumption api_productionconsum_country_of_origin_id_c7ff3293_fk_api_count; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_productionconsumption
    ADD CONSTRAINT api_productionconsum_country_of_origin_id_c7ff3293_fk_api_count FOREIGN KEY (country_of_origin_id) REFERENCES public.api_countryoforigin(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_productionconsumption api_productionconsum_origin_supplier_id_21147227_fk_api_origi; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_productionconsumption
    ADD CONSTRAINT api_productionconsum_origin_supplier_id_21147227_fk_api_origi FOREIGN KEY (origin_supplier_id) REFERENCES public.api_originsupplier(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_productionconsumption api_productionconsum_production_batch_id_709ee9de_fk_api_produ; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_productionconsumption
    ADD CONSTRAINT api_productionconsum_production_batch_id_709ee9de_fk_api_produ FOREIGN KEY (production_batch_id) REFERENCES public.api_productionbatch(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_productionconsumption api_productionconsum_source_receipt_id_b8697326_fk_api_origi; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_productionconsumption
    ADD CONSTRAINT api_productionconsum_source_receipt_id_b8697326_fk_api_origi FOREIGN KEY (source_receipt_id) REFERENCES public.api_originstockreceipt(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_productprice api_productprice_packaging_unit_id_35b74774_fk_api_packa; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_productprice
    ADD CONSTRAINT api_productprice_packaging_unit_id_35b74774_fk_api_packa FOREIGN KEY (packaging_unit_id) REFERENCES public.api_packagingunit(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_productprice api_productprice_product_id_3ebbd803_fk_api_product_id; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_productprice
    ADD CONSTRAINT api_productprice_product_id_3ebbd803_fk_api_product_id FOREIGN KEY (product_id) REFERENCES public.api_product(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_purchaseorder api_purchaseorder_approved_by_id_146abc28_fk_api_user_id; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_purchaseorder
    ADD CONSTRAINT api_purchaseorder_approved_by_id_146abc28_fk_api_user_id FOREIGN KEY (approved_by_id) REFERENCES public.api_user(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_purchaseorder api_purchaseorder_cancelled_by_id_17773813_fk_api_user_id; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_purchaseorder
    ADD CONSTRAINT api_purchaseorder_cancelled_by_id_17773813_fk_api_user_id FOREIGN KEY (cancelled_by_id) REFERENCES public.api_user(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_purchaseorder api_purchaseorder_created_by_id_9e44a396_fk_api_user_id; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_purchaseorder
    ADD CONSTRAINT api_purchaseorder_created_by_id_9e44a396_fk_api_user_id FOREIGN KEY (created_by_id) REFERENCES public.api_user(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_purchaseorder api_purchaseorder_rejected_by_id_788d60e3_fk_api_user_id; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_purchaseorder
    ADD CONSTRAINT api_purchaseorder_rejected_by_id_788d60e3_fk_api_user_id FOREIGN KEY (rejected_by_id) REFERENCES public.api_user(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_purchaseorder api_purchaseorder_submitted_by_id_de0a3239_fk_api_user_id; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_purchaseorder
    ADD CONSTRAINT api_purchaseorder_submitted_by_id_de0a3239_fk_api_user_id FOREIGN KEY (submitted_by_id) REFERENCES public.api_user(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_purchaseorder api_purchaseorder_supplier_id_910d3a1d_fk_api_supplier_id; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_purchaseorder
    ADD CONSTRAINT api_purchaseorder_supplier_id_910d3a1d_fk_api_supplier_id FOREIGN KEY (supplier_id) REFERENCES public.api_supplier(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_purchaseorder api_purchaseorder_warehouse_id_74fe9747_fk_api_warehouse_id; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_purchaseorder
    ADD CONSTRAINT api_purchaseorder_warehouse_id_74fe9747_fk_api_warehouse_id FOREIGN KEY (warehouse_id) REFERENCES public.api_warehouse(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_purchaseorderitem api_purchaseorderite_packaging_unit_id_cf831b14_fk_api_packa; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_purchaseorderitem
    ADD CONSTRAINT api_purchaseorderite_packaging_unit_id_cf831b14_fk_api_packa FOREIGN KEY (packaging_unit_id) REFERENCES public.api_packagingunit(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_purchaseorderitem api_purchaseorderite_purchase_order_id_c63069a9_fk_api_purch; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_purchaseorderitem
    ADD CONSTRAINT api_purchaseorderite_purchase_order_id_c63069a9_fk_api_purch FOREIGN KEY (purchase_order_id) REFERENCES public.api_purchaseorder(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_purchaseorderitem api_purchaseorderitem_product_id_f7b482dc_fk_api_product_id; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_purchaseorderitem
    ADD CONSTRAINT api_purchaseorderitem_product_id_f7b482dc_fk_api_product_id FOREIGN KEY (product_id) REFERENCES public.api_product(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_salesorder api_salesorder_approved_by_id_a3420a01_fk_api_user_id; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_salesorder
    ADD CONSTRAINT api_salesorder_approved_by_id_a3420a01_fk_api_user_id FOREIGN KEY (approved_by_id) REFERENCES public.api_user(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_salesorder api_salesorder_created_by_id_b660a2fe_fk_api_user_id; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_salesorder
    ADD CONSTRAINT api_salesorder_created_by_id_b660a2fe_fk_api_user_id FOREIGN KEY (created_by_id) REFERENCES public.api_user(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_salesorder api_salesorder_customer_id_f3a75dd2_fk_api_customer_id; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_salesorder
    ADD CONSTRAINT api_salesorder_customer_id_f3a75dd2_fk_api_customer_id FOREIGN KEY (customer_id) REFERENCES public.api_customer(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_salesorder api_salesorder_salesman_id_771e9668_fk_api_user_id; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_salesorder
    ADD CONSTRAINT api_salesorder_salesman_id_771e9668_fk_api_user_id FOREIGN KEY (salesman_id) REFERENCES public.api_user(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_salesorderitem api_salesorderitem_order_id_025e0791_fk_api_salesorder_id; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_salesorderitem
    ADD CONSTRAINT api_salesorderitem_order_id_025e0791_fk_api_salesorder_id FOREIGN KEY (order_id) REFERENCES public.api_salesorder(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_salesorderitem api_salesorderitem_packaging_unit_id_af286e2d_fk_api_packa; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_salesorderitem
    ADD CONSTRAINT api_salesorderitem_packaging_unit_id_af286e2d_fk_api_packa FOREIGN KEY (packaging_unit_id) REFERENCES public.api_packagingunit(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_salesorderitem api_salesorderitem_product_id_bcf54c8d_fk_api_product_id; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_salesorderitem
    ADD CONSTRAINT api_salesorderitem_product_id_bcf54c8d_fk_api_product_id FOREIGN KEY (product_id) REFERENCES public.api_product(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_stockbatch api_stockbatch_country_of_origin_id_3356b4e9_fk_api_count; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_stockbatch
    ADD CONSTRAINT api_stockbatch_country_of_origin_id_3356b4e9_fk_api_count FOREIGN KEY (country_of_origin_id) REFERENCES public.api_countryoforigin(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_stockbatch api_stockbatch_origin_supplier_id_e7e4da97_fk_api_origi; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_stockbatch
    ADD CONSTRAINT api_stockbatch_origin_supplier_id_e7e4da97_fk_api_origi FOREIGN KEY (origin_supplier_id) REFERENCES public.api_originsupplier(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_stockbatch api_stockbatch_product_id_b4634d69_fk_api_product_id; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_stockbatch
    ADD CONSTRAINT api_stockbatch_product_id_b4634d69_fk_api_product_id FOREIGN KEY (product_id) REFERENCES public.api_product(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_stockbatch api_stockbatch_production_batch_id_7b48c3be_fk_api_produ; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_stockbatch
    ADD CONSTRAINT api_stockbatch_production_batch_id_7b48c3be_fk_api_produ FOREIGN KEY (production_batch_id) REFERENCES public.api_productionbatch(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_stockbatch api_stockbatch_source_receipt_id_1281c934_fk_api_origi; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_stockbatch
    ADD CONSTRAINT api_stockbatch_source_receipt_id_1281c934_fk_api_origi FOREIGN KEY (source_receipt_id) REFERENCES public.api_originstockreceipt(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_stockbatch api_stockbatch_warehouse_id_73bcae18_fk_api_warehouse_id; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_stockbatch
    ADD CONSTRAINT api_stockbatch_warehouse_id_73bcae18_fk_api_warehouse_id FOREIGN KEY (warehouse_id) REFERENCES public.api_warehouse(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_stocklocation api_stocklocation_salesman_id_111abbd1_fk_api_user_id; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_stocklocation
    ADD CONSTRAINT api_stocklocation_salesman_id_111abbd1_fk_api_user_id FOREIGN KEY (salesman_id) REFERENCES public.api_user(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_stocklocation api_stocklocation_warehouse_id_1edc9fb6_fk_api_warehouse_id; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_stocklocation
    ADD CONSTRAINT api_stocklocation_warehouse_id_1edc9fb6_fk_api_warehouse_id FOREIGN KEY (warehouse_id) REFERENCES public.api_warehouse(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_stockmovement api_stockmovement_batch_id_4cf5652f_fk_api_stockbatch_id; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_stockmovement
    ADD CONSTRAINT api_stockmovement_batch_id_4cf5652f_fk_api_stockbatch_id FOREIGN KEY (batch_id) REFERENCES public.api_stockbatch(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_stockmovement api_stockmovement_cancelled_by_id_cc41c17e_fk_api_user_id; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_stockmovement
    ADD CONSTRAINT api_stockmovement_cancelled_by_id_cc41c17e_fk_api_user_id FOREIGN KEY (cancelled_by_id) REFERENCES public.api_user(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_stockmovement api_stockmovement_created_by_id_9ef31483_fk_api_user_id; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_stockmovement
    ADD CONSTRAINT api_stockmovement_created_by_id_9ef31483_fk_api_user_id FOREIGN KEY (created_by_id) REFERENCES public.api_user(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_stockmovement api_stockmovement_destination_location_94f78684_fk_api_stock; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_stockmovement
    ADD CONSTRAINT api_stockmovement_destination_location_94f78684_fk_api_stock FOREIGN KEY (destination_location_id) REFERENCES public.api_stocklocation(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_stockmovement api_stockmovement_packaging_unit_id_4540723f_fk_api_packa; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_stockmovement
    ADD CONSTRAINT api_stockmovement_packaging_unit_id_4540723f_fk_api_packa FOREIGN KEY (packaging_unit_id) REFERENCES public.api_packagingunit(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_stockmovement api_stockmovement_product_id_86957177_fk_api_product_id; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_stockmovement
    ADD CONSTRAINT api_stockmovement_product_id_86957177_fk_api_product_id FOREIGN KEY (product_id) REFERENCES public.api_product(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_stockmovement api_stockmovement_production_batch_id_8975dc6f_fk_api_produ; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_stockmovement
    ADD CONSTRAINT api_stockmovement_production_batch_id_8975dc6f_fk_api_produ FOREIGN KEY (production_batch_id) REFERENCES public.api_productionbatch(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_stockmovement api_stockmovement_reversed_by_movement_a0c3c447_fk_api_stock; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_stockmovement
    ADD CONSTRAINT api_stockmovement_reversed_by_movement_a0c3c447_fk_api_stock FOREIGN KEY (reversed_by_movement_id) REFERENCES public.api_stockmovement(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_stockmovement api_stockmovement_source_location_id_8b3f0607_fk_api_stock; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_stockmovement
    ADD CONSTRAINT api_stockmovement_source_location_id_8b3f0607_fk_api_stock FOREIGN KEY (source_location_id) REFERENCES public.api_stocklocation(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_stockreturnrequest api_stockreturnreque_movement_id_49b4584f_fk_api_stock; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_stockreturnrequest
    ADD CONSTRAINT api_stockreturnreque_movement_id_49b4584f_fk_api_stock FOREIGN KEY (movement_id) REFERENCES public.api_stockmovement(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_stockreturnrequest api_stockreturnreque_packaging_unit_id_33000387_fk_api_packa; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_stockreturnrequest
    ADD CONSTRAINT api_stockreturnreque_packaging_unit_id_33000387_fk_api_packa FOREIGN KEY (packaging_unit_id) REFERENCES public.api_packagingunit(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_stockreturnrequest api_stockreturnreque_warehouse_id_b4e20666_fk_api_wareh; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_stockreturnrequest
    ADD CONSTRAINT api_stockreturnreque_warehouse_id_b4e20666_fk_api_wareh FOREIGN KEY (warehouse_id) REFERENCES public.api_warehouse(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_stockreturnrequest api_stockreturnrequest_batch_id_b989fcef_fk_api_stockbatch_id; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_stockreturnrequest
    ADD CONSTRAINT api_stockreturnrequest_batch_id_b989fcef_fk_api_stockbatch_id FOREIGN KEY (batch_id) REFERENCES public.api_stockbatch(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_stockreturnrequest api_stockreturnrequest_confirmed_by_id_c92004e2_fk_api_user_id; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_stockreturnrequest
    ADD CONSTRAINT api_stockreturnrequest_confirmed_by_id_c92004e2_fk_api_user_id FOREIGN KEY (confirmed_by_id) REFERENCES public.api_user(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_stockreturnrequest api_stockreturnrequest_created_by_id_cb611c76_fk_api_user_id; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_stockreturnrequest
    ADD CONSTRAINT api_stockreturnrequest_created_by_id_cb611c76_fk_api_user_id FOREIGN KEY (created_by_id) REFERENCES public.api_user(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_stockreturnrequest api_stockreturnrequest_product_id_3d3ba849_fk_api_product_id; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_stockreturnrequest
    ADD CONSTRAINT api_stockreturnrequest_product_id_3d3ba849_fk_api_product_id FOREIGN KEY (product_id) REFERENCES public.api_product(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_stockreturnrequest api_stockreturnrequest_salesman_id_7d98736e_fk_api_user_id; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_stockreturnrequest
    ADD CONSTRAINT api_stockreturnrequest_salesman_id_7d98736e_fk_api_user_id FOREIGN KEY (salesman_id) REFERENCES public.api_user(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_user_groups api_user_groups_group_id_3af85785_fk_auth_group_id; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_user_groups
    ADD CONSTRAINT api_user_groups_group_id_3af85785_fk_auth_group_id FOREIGN KEY (group_id) REFERENCES public.auth_group(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_user_groups api_user_groups_user_id_a5ff39fa_fk_api_user_id; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_user_groups
    ADD CONSTRAINT api_user_groups_user_id_a5ff39fa_fk_api_user_id FOREIGN KEY (user_id) REFERENCES public.api_user(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_user_user_permissions api_user_user_permis_permission_id_305b7fea_fk_auth_perm; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_user_user_permissions
    ADD CONSTRAINT api_user_user_permis_permission_id_305b7fea_fk_auth_perm FOREIGN KEY (permission_id) REFERENCES public.auth_permission(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: api_user_user_permissions api_user_user_permissions_user_id_f3945d65_fk_api_user_id; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.api_user_user_permissions
    ADD CONSTRAINT api_user_user_permissions_user_id_f3945d65_fk_api_user_id FOREIGN KEY (user_id) REFERENCES public.api_user(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: auth_group_permissions auth_group_permissio_permission_id_84c5c92e_fk_auth_perm; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.auth_group_permissions
    ADD CONSTRAINT auth_group_permissio_permission_id_84c5c92e_fk_auth_perm FOREIGN KEY (permission_id) REFERENCES public.auth_permission(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: auth_group_permissions auth_group_permissions_group_id_b120cbf9_fk_auth_group_id; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.auth_group_permissions
    ADD CONSTRAINT auth_group_permissions_group_id_b120cbf9_fk_auth_group_id FOREIGN KEY (group_id) REFERENCES public.auth_group(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: auth_permission auth_permission_content_type_id_2f476e4b_fk_django_co; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.auth_permission
    ADD CONSTRAINT auth_permission_content_type_id_2f476e4b_fk_django_co FOREIGN KEY (content_type_id) REFERENCES public.django_content_type(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: django_admin_log django_admin_log_content_type_id_c4bce8eb_fk_django_co; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.django_admin_log
    ADD CONSTRAINT django_admin_log_content_type_id_c4bce8eb_fk_django_co FOREIGN KEY (content_type_id) REFERENCES public.django_content_type(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: django_admin_log django_admin_log_user_id_c564eba6_fk_api_user_id; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.django_admin_log
    ADD CONSTRAINT django_admin_log_user_id_c564eba6_fk_api_user_id FOREIGN KEY (user_id) REFERENCES public.api_user(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: token_blacklist_blacklistedtoken token_blacklist_blacklistedtoken_token_id_3cc7fe56_fk; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.token_blacklist_blacklistedtoken
    ADD CONSTRAINT token_blacklist_blacklistedtoken_token_id_3cc7fe56_fk FOREIGN KEY (token_id) REFERENCES public.token_blacklist_outstandingtoken(id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: token_blacklist_outstandingtoken token_blacklist_outs_user_id_83bc629a_fk_api_user_; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.token_blacklist_outstandingtoken
    ADD CONSTRAINT token_blacklist_outs_user_id_83bc629a_fk_api_user_ FOREIGN KEY (user_id) REFERENCES public.api_user(id) DEFERRABLE INITIALLY DEFERRED;


--
-- PostgreSQL database dump complete
--

\unrestrict R718iv6qVNG26YLPwiU4Y6oaC6TfTbsehxBRqrzCHmNfoUa71ybrnF6l6ofK5Fe

