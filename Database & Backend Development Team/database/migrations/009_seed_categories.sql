CREATE TEMP TABLE seed_categories (
    slug text PRIMARY KEY,
    name text NOT NULL,
    parent_slug text,
    coicop_code text,
    depth integer NOT NULL
);

INSERT INTO seed_categories VALUES
('groceries','Groceries',NULL,'01',1),
('alcohol-tobacco','Alcohol & Tobacco',NULL,'02',1),
('fashion','Fashion',NULL,'03',1),
('housing','Housing & Utilities',NULL,'04',1),
('home-living','Home & Living',NULL,'05',1),
('health','Health',NULL,'06',1),
('transport','Vehicles & Transport',NULL,'07',1),
('electronics','Electronics & Communication',NULL,'08',1),
('recreation','Sports, Recreation & Culture',NULL,'09',1),
('education','Education',NULL,'10',1),
('restaurants-accommodation','Restaurants & Accommodation',NULL,'11',1),
('finance','Insurance & Finance',NULL,'12',1),
('personal-care','Personal Care & Other Services',NULL,'13',1),

('food','Food','groceries','011',2),
('beverages','Non-alcoholic Beverages','groceries','012',2),
('alcohol','Alcoholic Beverages','alcohol-tobacco','021',2),
('tobacco','Tobacco','alcohol-tobacco','023',2),

('clothing','Clothing','fashion','031',2),
('footwear','Footwear','fashion','032',2),
('mens-tshirts','Men''s T-Shirts','clothing','0312117',3),
('womens-tshirts','Women''s T-Shirts','clothing','0312224',3),
('mens-shirts','Men''s Shirts','clothing','0312115',3),
('womens-shirts','Women''s Shirts','clothing','0312222',3),
('mens-sweaters','Men''s Sweaters','clothing','0312112',3),
('womens-sweaters','Women''s Sweaters','clothing','0312219',3),
('mens-trousers','Men''s Trousers','clothing','0312110',3),
('womens-trousers','Women''s Trousers','clothing','0312216',3),
('dresses','Dresses','clothing','0312213',3),
('mens-footwear','Men''s Footwear','footwear','03211',3),
('womens-footwear','Women''s Footwear','footwear','03212',3),
('childrens-footwear','Children''s Footwear','footwear','03213',3),

('rent','Rent','housing','041',2),
('utilities','Energy & Fuel','housing','045',2),
('furniture','Furniture','home-living','051',2),
('home-textiles','Home Textiles','home-living','052',2),
('appliances','Home Appliances','home-living','053',2),
('cleaning','Household Maintenance','home-living','056',2),

('health-products','Medicines & Health Products','health','061',2),
('health-services','Outpatient Services','health','062',2),

('cars','Cars','transport','0711',2),
('new-cars','New Cars','cars','07111',3),
('used-cars','Used Cars','cars',NULL,3),
('petrol-cars','Petrol Cars','new-cars','0711104',4),
('hybrid-cars','Hybrid Cars','new-cars','0711107',4),
('electric-cars','Electric Cars','new-cars','0711109',4),
('motorcycles','Motorcycles','transport','0712',2),
('bicycles','Bicycles','transport','0713',2),

('mobile-phones','Mobile Phones','electronics','0812',2),
('smartphones','Smartphones','mobile-phones',NULL,3),
('feature-phones','Feature Phones','mobile-phones',NULL,3),
('computers','Computers & Tablets','electronics','08131',2),
('laptops','Laptops','computers',NULL,3),
('desktops','Desktops','computers',NULL,3),
('tablets','Tablets','computers',NULL,3),
('computer-peripherals','Computer Peripherals','electronics','08132',2),
('audio-video','Audio & Video','electronics','0814',2),
('televisions','Televisions','audio-video','0814007',3),
('audio-video-equipment','Audio-Video Equipment','audio-video','0814001',3),
('electronics-accessories','Accessories','electronics','08192',2),
('communication-services','Communication Services','electronics','083',2),

('recreational-goods','Recreational Goods','recreation','092',2),
('pets-garden','Pets & Garden','recreation','093',2),
('recreational-services','Recreational Services','recreation','094',2),
('cultural-services','Cultural Services','recreation','096',2),
('books-stationery','Books & Stationery','recreation','097',2),
('holidays','Package Holidays','recreation','098',2),

('primary-education','Primary & Early Education','education','101',2),
('secondary-education','Secondary Education','education','102',2),
('higher-education','Higher Education','education','104',2),

('restaurants','Restaurants','restaurants-accommodation','111',2),
('accommodation','Accommodation','restaurants-accommodation','112',2),
('hotels','Hotels','accommodation','11201',3),
('dormitories','University Dormitories','accommodation','11203',3),
('private-dormitories','Private Dormitories','dormitories','1120301',4),
('public-dormitories','Public Dormitories','dormitories','1120398',4),

('insurance','Insurance','finance','121',2),
('banking','Banking Services','finance','122',2),
('credit-card-fees','Credit Card Annual Fees','banking','1222002',3),
('banking-fees','Other Banking Fees','banking','1222001',3),
('transfer-fees','Money Transfer Fees','banking','1229101',3),

('beauty','Beauty & Personal Care','personal-care','131',2),
('cosmetics','Cosmetics','beauty','1312023',3),
('perfumes','Perfumes','beauty','1312019',3),
('deodorants','Deodorants','beauty','1312020',3),
('hair-care','Hair Care','beauty','1312025',3),
('sun-care','Sun Care','beauty','1312024',3),
('oral-care','Oral Care','beauty',NULL,3),
('personal-care-appliances','Personal Care Appliances','beauty','1311',3);

DO $$
BEGIN
    IF EXISTS (
        SELECT 1
        FROM seed_categories s
        LEFT JOIN public.coicop c ON c.code = s.coicop_code
        WHERE s.coicop_code IS NOT NULL
          AND c.code IS NULL
    ) THEN
        RAISE EXCEPTION 'Unknown COICOP mapping';
    END IF;
END $$;

DO $$
DECLARE
    lvl integer;
BEGIN
    FOR lvl IN 1..4 LOOP
        INSERT INTO pricematch.categories
            (name, slug, parent_id)
        SELECT s.name, s.slug, p.id
        FROM seed_categories s
        LEFT JOIN pricematch.categories p
            ON p.slug = s.parent_slug
        WHERE s.depth = lvl
          AND (s.parent_slug IS NULL OR p.id IS NOT NULL)
        ON CONFLICT (slug) DO NOTHING;
    END LOOP;

    IF EXISTS (
        SELECT 1 FROM seed_categories s
        LEFT JOIN pricematch.categories c
            ON c.slug = s.slug
        WHERE c.id IS NULL
    ) THEN
        RAISE EXCEPTION 'Category insertion incomplete';
    END IF;
END $$;

INSERT INTO pricematch.category_mappings
    (category_id, coicop_code, mapping_method)
SELECT c.id, s.coicop_code, 'manual'
FROM seed_categories s
JOIN pricematch.categories c ON c.slug = s.slug
WHERE s.coicop_code IS NOT NULL
ON CONFLICT DO NOTHING;

INSERT INTO pricematch.category_mappings
    (category_id, coicop_code, mapping_method)
SELECT c.id, v.code, 'manual'
FROM (VALUES
    ('mobile-phones','0812002'),
    ('computers','0813101'),
    ('oral-care','1312002'),
    ('oral-care','1312016')
) AS v(slug,code)
JOIN pricematch.categories c ON c.slug = v.slug
JOIN public.coicop co ON co.code = v.code
ON CONFLICT DO NOTHING;

DROP TABLE seed_categories;
