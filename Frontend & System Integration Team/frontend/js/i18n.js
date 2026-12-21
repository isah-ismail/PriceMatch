(() => {
    const strings = {
        "Email verification and password recovery are not available yet.": ["E-posta doğrulama ve şifre kurtarma henüz mevcut değil.", "التحقق من البريد الإلكتروني واستعادة كلمة المرور غير متاحين بعد."],
        "Please enter your email address and password.": ["Lütfen e-posta adresinizi ve şifrenizi girin.", "يرجى إدخال بريدك الإلكتروني وكلمة المرور."],
        "Authentication could not be completed. Please try again.": ["Kimlik doğrulama tamamlanamadı. Lütfen tekrar deneyin.", "تعذرت المصادقة. يرجى المحاولة مرة أخرى."],
        "FIYATTO ACCOUNT": ["FIYATTO HESABI", "حساب FIYATTO"],
        "FIYATTO PRICE WATCH": ["FIYATTO FİYAT TAKİBİ", "متابعة أسعار FIYATTO"],
        "Please enter a valid email address and password.": ["Lütfen geçerli bir e-posta adresi ve şifre girin.", "يرجى إدخال بريد إلكتروني صالح وكلمة مرور."],
        "Please wait…": ["Lütfen bekleyin…", "يرجى الانتظار…"],
        "15–128 characters": ["15–128 karakter", "15–128 حرفًا"],
        "Close dialog": ["Pencereyi kapat", "إغلاق النافذة"],
        "Price alert created.": ["Fiyat alarmı oluşturuldu.", "تم إنشاء تنبيه السعر."],
        "Enter a target price greater than zero.": ["Sıfırdan büyük bir hedef fiyat girin.", "أدخل سعرًا مستهدفًا أكبر من الصفر."],
        "Delete this price alert?": ["Bu fiyat alarmı silinsin mi?", "هل تريد حذف تنبيه السعر هذا؟"],
        "View product": ["Ürünü görüntüle", "عرض المنتج"],
        "Product": ["Ürün", "المنتج"],
        "Share product": ["Ürünü paylaş", "مشاركة المنتج"],
        "Product link copied.": ["Ürün bağlantısı kopyalandı.", "تم نسخ رابط المنتج."],
        "Copy this product link": ["Bu ürün bağlantısını kopyalayın", "انسخ رابط المنتج هذا"],
        "Price Alerts | Fiyatto": ["Fiyat Alarmları | Fiyatto", "تنبيهات الأسعار | Fiyatto"],
        "My price alerts": ["Fiyat alarmlarım", "تنبيهات الأسعار الخاصة بي"],
        "PERSONAL PRICE WATCH": ["KİŞİSEL FİYAT TAKİBİ", "متابعة السعر الشخصية"],
        "Wait for the": ["Bekleyin", "انتظر"],
        "right price.": ["doğru fiyatı.", "السعر المناسب."],
        "Manage the products and price levels you're keeping an eye on.": ["Takip ettiğiniz ürünleri ve fiyat seviyelerini yönetin.", "أدر المنتجات ومستويات الأسعار التي تتابعها."],
        "YOUR PRICE WATCH": ["FİYAT TAKİBİNIZ", "متابعة الأسعار الخاصة بك"],
        "Alerts are checked against the latest recorded price observations.": ["Alarmlar en son kaydedilen fiyat gözlemlerine göre kontrol edilir.", "تتم مراجعة التنبيهات وفق أحدث الأسعار المسجلة."],
        "Loading price alerts…": ["Fiyat alarmları yükleniyor…", "جارٍ تحميل تنبيهات الأسعار…"],
        "Price alerts couldn't be loaded": ["Fiyat alarmları yüklenemedi", "تعذر تحميل تنبيهات الأسعار"],
        "Price alerts are evaluated when read against recorded prices. Email notification delivery is not implemented yet.": ["Fiyat alarmları görüntülendiğinde kaydedilen fiyatlara göre değerlendirilir. E-posta bildirimi henüz uygulanmadı.", "يتم تقييم تنبيهات الأسعار عند قراءتها مقابل الأسعار المسجلة. لم يتم تنفيذ إرسال إشعارات البريد الإلكتروني بعد."],

        "Browse all departments": ["Tüm kategorilere göz atın", "تصفح جميع الأقسام"],
        "Product categories": ["Ürün kategorileri", "فئات المنتجات"],
        "Close category menu": ["Kategori menüsünü kapat", "إغلاق قائمة الفئات"],
        "Show ": ["Göster ", "عرض "],
        "Hide ": ["Gizle ", "إخفاء "],
        " subcategories": [" alt kategori", " فئات فرعية"],
        "Compare with clarity. Choose with confidence.": ["Net bir şekilde karşılaştırın. Güvenle seçim yapın.", "قارن بوضوح. واختر بثقة."],
        "Explore products ↗": ["Ürünleri keşfedin ↗", "استكشف المنتجات ↗"],
        "Explore products, compare retailers, and discover the offer that feels right.": ["Ürünleri keşfedin, mağazaları karşılaştırın ve size en uygun teklifi bulun.", "استكشف المنتجات، وقارن المتاجر، واكتشف العرض الأنسب لك."],
        "YOUR RESULTS": ["SONUÇLARINIZ", "نتائجك"],
        "THE SMARTER WAY TO SHOP": ["DAHA AKILLI ALIŞVERİŞ", "الطريقة الأذكى للتسوق"],
        "Compare stores. Choose with confidence.": ["Mağazaları karşılaştırın. Güvenle seçim yapın.", "قارن المتاجر. واختر بثقة."],
        "Good choices.": ["İyi seçimler.", "اختيارات موفقة."],
        "Better prices.": ["Daha iyi fiyatlar.", "أسعار أفضل."],
        "Find the products you love, compare offers from different stores, and choose with confidence.": ["Sevdiğiniz ürünleri bulun, farklı mağazaların tekliflerini karşılaştırın ve güvenle seçim yapın.", "اعثر على المنتجات التي تحبها، وقارن عروض المتاجر المختلفة، واختر بثقة."],
        "Explore retailers": ["Mağazaları keşfedin", "اكتشف المتاجر"],
        "One search": ["Tek arama", "بحث واحد"],
        "Multiple stores": ["Birden fazla mağaza", "متاجر متعددة"],
        "Your favourites": ["Favorileriniz", "مفضلاتك"],
        "Keep them close": ["Her zaman elinizin altında", "احتفظ بها بالقرب منك"],
        "YOUR NEXT FIND": ["SIRADAKİ KEŞFİNİZ", "اكتشافك القادم"],
        "Compare with clarity.": ["Net bir şekilde karşılaştırın.", "قارن بوضوح."],
        "Offers at a glance": ["Teklifler bir bakışta", "العروض بنظرة واحدة"],
        "BEST VALUE": ["EN İYİ DEĞER", "أفضل قيمة"],
        "Compare retailer offers": ["Mağaza tekliflerini karşılaştırın", "قارن عروض المتاجر"],
        "DISCOVER MORE": ["DAHA FAZLASINI KEŞFEDİN", "اكتشف المزيد"],
        "SCROLL TO EXPLORE": ["KEŞFETMEK İÇİN KAYDIRIN", "مرر للاستكشاف"],
        "Search once": ["Bir kez arayın", "ابحث مرة واحدة"],
        "Start with what you need": ["İhtiyacınız olanla başlayın", "ابدأ بما تحتاجه"],
        "Compare options": ["Seçenekleri karşılaştırın", "قارن الخيارات"],
        "See offers side by side": ["Teklifleri yan yana görün", "شاهد العروض جنبًا إلى جنب"],
        "Choose confidently": ["Güvenle seçin", "اختر بثقة"],
        "Go to the retailer": ["Mağazaya gidin", "انتقل إلى المتجر"],
        "Find your category.": ["Kategorinizi bulun.", "اعثر على فئتك."],
        "From everyday essentials to the latest technology.": ["Günlük ihtiyaçlardan en yeni teknolojiye.", "من الاحتياجات اليومية إلى أحدث التقنيات."],
        "Explore all products": ["Tüm ürünleri keşfedin", "استكشف جميع المنتجات"],
        "Shopping should feel good.": ["Alışveriş keyif vermeli.", "يجب أن يكون التسوق ممتعًا."],
        "Overpaying shouldn't.": ["Fazla ödemek değil.", "لكن ليس دفع المزيد."],
        "Fiyatto brings product choices and retailer offers into one clear place, so you can spend less time searching and more time choosing.": ["Fiyatto ürün seçeneklerini ve mağaza tekliflerini tek bir yerde toplar; böylece aramaya daha az, doğru seçimi yapmaya daha çok zaman ayırırsınız.", "يجمع Fiyatto خيارات المنتجات وعروض المتاجر في مكان واضح واحد، لتقضي وقتًا أقل في البحث ووقتًا أكثر في الاختيار."],
        "Start comparing": ["Karşılaştırmaya başlayın", "ابدأ المقارنة"],
        "Made for smarter shopping.": ["Daha akıllı alışveriş için tasarlandı.", "صُمم لتسوق أكثر ذكاءً."],
        "Find what": ["Aradığınızı", "اعثر على ما"],
        "fits you.": ["size uygun bulun.", "يناسبك."],
        "Explore products, compare retailers, and discover the offer that feels right.": ["Ürünleri keşfedin, mağazaları karşılaştırın ve size en uygun teklifi bulun.", "استكشف المنتجات، وقارن المتاجر، واكتشف العرض الأنسب لك."],
        "Sort by": ["Sıralama", "ترتيب حسب"],
        "PRODUCT": ["ÜRÜN", "منتج"],
        "PRODUCT OVERVIEW": ["ÜRÜNE GENEL BAKIŞ", "نظرة عامة على المنتج"],
        "A closer look at your choice.": ["Seçiminize daha yakından bakın.", "ألقِ نظرة أقرب على اختيارك."],
        "LOWEST RECORDED": ["KAYDEDİLEN EN DÜŞÜK", "أقل سعر مسجل"],
        "RETAILERS": ["MAĞAZALAR", "المتاجر"],
        "OFFERS": ["TEKLİFLER", "العروض"],
        "Compare recorded offers from retailers.": ["Mağazaların kaydedilen tekliflerini karşılaştırın.", "قارن العروض المسجلة من المتاجر."],
        "COMPARE YOUR OPTIONS": ["SEÇENEKLERİNİZİ KARŞILAŞTIRIN", "قارن خياراتك"],
        "Retailer offers": ["Mağaza teklifleri", "عروض المتاجر"],
        "DISCOVER SIMILAR PRODUCTS": ["BENZER ÜRÜNLERİ KEŞFEDİN", "اكتشف منتجات مشابهة"],
        "Similar products": ["Benzer ürünler", "منتجات مشابهة"],
        "Previous similar products": ["Önceki benzer ürünler", "المنتجات المشابهة السابقة"],
        "Next similar products": ["Sonraki benzer ürünler", "المنتجات المشابهة التالية"],
        "Popular products by category": ["Kategorilere göre popüler ürünler", "المنتجات الشائعة حسب الفئة"],
        "Explore popular products from each category.": ["Her kategoride öne çıkan ürünleri keşfedin.", "اكتشف المنتجات الشائعة من كل فئة."],
        "This product has no recorded price.": ["Bu ürün için kaydedilmiş fiyat yok.", "لا يوجد سعر مسجل لهذا المنتج."],
        "POPULAR PRODUCTS": ["POPÜLER ÜRÜNLER", "المنتجات الشائعة"],
        "Compare similar products from the same brand and category.": ["Aynı marka ve kategorideki benzer ürünleri karşılaştırın.", "قارن منتجات مشابهة من العلامة التجارية والفئة نفسيهما."],
        "YOUR PERSONAL COLLECTION": ["KİŞİSEL KOLEKSİYONUNUZ", "مجموعتك الشخصية"],
        "Things you": ["Sevdikleriniz", "أشياء"],
        "love.": ["burada.", "تحبها."],
        "Your saved products, gathered in one place.": ["Kaydettiğiniz ürünler tek bir yerde.", "منتجاتك المحفوظة مجمعة في مكان واحد."],
        "SAVED FOR LATER": ["SONRA İÇİN KAYDEDİLDİ", "محفوظة لوقت لاحق"],
        "Continue exploring": ["Keşfetmeye devam edin", "تابع الاستكشاف"],
        "Back home": ["Ana sayfaya dön", "العودة للرئيسية"],
        "PRICE": ["FİYAT", "السعر"],
        "COMPARE": ["KARŞILAŞTIR", "قارن"],
        "CHOOSE": ["SEÇ", "اختر"],
        "Fiyatto — Find the Best Price": ["Fiyatto — En İyi Fiyatı Bulun", "Fiyatto — اعثر على أفضل سعر"], "Search Products | Fiyatto": ["Ürün Ara | Fiyatto", "البحث عن المنتجات | Fiyatto"], "Product Comparison | Fiyatto": ["Ürün Karşılaştırması | Fiyatto", "مقارنة المنتجات | Fiyatto"], "Favorites | Fiyatto": ["Favoriler | Fiyatto", "المفضلة | Fiyatto"],
        "Home": ["Ana Sayfa", "الرئيسية"], "Products": ["Ürünler", "المنتجات"], "Categories": ["Kategoriler", "الفئات"],
        "Explore Products": ["Ürünleri Keşfet", "استكشف المنتجات"], "All Products": ["Tüm Ürünler", "كل المنتجات"],
        "Back to Products": ["Ürünlere Dön", "العودة إلى المنتجات"], "SHOP BY CATEGORY": ["KATEGORİYE GÖRE ALIŞVERİŞ", "تسوّق حسب الفئة"],
        "Browse popular sections": ["Popüler bölümlere göz atın", "تصفح الأقسام الشائعة"], "Computers, phones and more": ["Bilgisayarlar, telefonlar ve daha fazlası", "الحواسيب والهواتف والمزيد"],
        "Clothing and accessories": ["Giyim ve aksesuarlar", "الملابس والإكسسوارات"], "Everything for your home": ["Eviniz için her şey", "كل ما تحتاجه لمنزلك"],
        "Games and accessories": ["Oyunlar ve aksesuarlar", "الألعاب والإكسسوارات"], "Explore popular categories": ["Popüler kategorileri keşfedin", "استكشف الفئات الشائعة"], "Find products across our main shopping categories.": ["Ana alışveriş kategorilerimizdeki ürünleri keşfedin.", "اعثر على المنتجات ضمن فئات التسوق الرئيسية."], "Browse all products": ["Tüm ürünlere göz atın", "تصفح جميع المنتجات"], "Explore category": ["Kategoriyi keşfet", "استكشف الفئة"], "EXAMPLE": ["ÖRNEK", "مثال"],
        "SMARTER SHOPPING STARTS HERE": ["AKILLI ALIŞVERİŞ BURADA BAŞLAR", "التسوق الأذكى يبدأ من هنا"],
        "Find the best price.": ["En iyi fiyatı bulun.", "اعثر على أفضل سعر."], "Every single time.": ["Her seferinde.", "في كل مرة."],
        "Compare prices from different online stores in Türkiye. Find your favourite products without overpaying.": ["Türkiye'deki farklı online mağazaların fiyatlarını karşılaştırın. Favori ürünlerinizi fazla ödemeden bulun.", "قارن الأسعار في المتاجر الإلكترونية المختلفة في تركيا. اعثر على منتجاتك المفضلة دون دفع أكثر."],
        "Search for a product...": ["Bir ürün arayın...", "ابحث عن منتج..."], "Search products...": ["Ürün ara...", "ابحث عن المنتجات..."], "Search": ["Ara", "بحث"],
        "Compare prices": ["Fiyatları karşılaştırın", "قارن الأسعار"], "Discover better deals": ["Daha iyi fırsatları keşfedin", "اكتشف عروضًا أفضل"], "Shop smarter": ["Akıllıca alışveriş yapın", "تسوق بذكاء"],
        "PRICE COMPARISON": ["FİYAT KARŞILAŞTIRMASI", "مقارنة الأسعار"], "Compare available offers": ["Mevcut teklifleri karşılaştırın", "قارن العروض المتاحة"],
        "BEST PRICE": ["EN İYİ FİYAT", "أفضل سعر"], "You could save ₺600": ["₺600 tasarruf edebilirsiniz", "يمكنك توفير ₺600"],
        "MAKE BETTER DECISIONS": ["DAHA İYİ KARARLAR VERİN", "اتخذ قرارات أفضل"], "Don't pay more than you have to.": ["Gereğinden fazla ödemeyin.", "لا تدفع أكثر مما ينبغي."],
        "One search. Multiple stores. Better prices.": ["Tek arama. Birden fazla mağaza. Daha iyi fiyatlar.", "بحث واحد. متاجر متعددة. أسعار أفضل."], "Start comparing →": ["Karşılaştırmaya Başla →", "ابدأ المقارنة ←"],
        "Compare smarter. Shop better.": ["Akıllıca karşılaştırın. Daha iyi alışveriş yapın.", "قارن بذكاء. تسوق بشكل أفضل."], "© 2026 Fiyatto. All rights reserved.": ["© 2026 Fiyatto. Tüm hakları saklıdır.", "© 2026 Fiyatto. جميع الحقوق محفوظة."], "Wireless Headphones": ["Kablosuz Kulaklık", "سماعات لاسلكية"],
        "PRODUCT DISCOVERY": ["ÜRÜN KEŞFİ", "اكتشاف المنتجات"], "Find what you're looking for.": ["Aradığınızı bulun.", "اعثر على ما تبحث عنه."],
        "Compare products and discover the best available prices.": ["Ürünleri karşılaştırın ve mevcut en iyi fiyatları keşfedin.", "قارن المنتجات واكتشف أفضل الأسعار المتاحة."],
        "Recommended": ["Önerilen", "موصى به"], "Price: Low to High": ["Fiyat: Artan", "السعر: من الأقل إلى الأعلى"], "Price: High to Low": ["Fiyat: Azalan", "السعر: من الأعلى إلى الأقل"],
        "Sort products": ["Ürünleri sırala", "ترتيب المنتجات"], "First page": ["İlk sayfa", "الصفحة الأولى"], "Previous page": ["Önceki sayfa", "الصفحة السابقة"], "Next page": ["Sonraki sayfa", "الصفحة التالية"], "Previous": ["Önceki", "السابق"], "Next": ["Sonraki", "التالي"], "Last page": ["Son sayfa", "الصفحة الأخيرة"], "Page": ["Sayfa", "صفحة"], "Loading products…": ["Ürünler yükleniyor…", "جارٍ تحميل المنتجات…"], "Load more": ["Daha Fazla Yükle", "تحميل المزيد"], "Retry loading": ["Yeniden Dene", "أعد المحاولة"], "Loading more products…": ["Daha fazla ürün yükleniyor…", "جارٍ تحميل المزيد من المنتجات…"], "Could not load more products. Try again.": ["Daha fazla ürün yüklenemedi. Tekrar deneyin.", "تعذر تحميل المزيد من المنتجات. حاول مرة أخرى."], "Results for": ["Arama sonuçları:", "نتائج البحث عن"],
        "Products are temporarily unavailable": ["Ürünler şu anda kullanılamıyor", "المنتجات غير متاحة مؤقتًا"], "The product service could not be reached.": ["Ürün hizmetine ulaşılamadı.", "تعذر الوصول إلى خدمة المنتجات."],
        "Try again": ["Tekrar Dene", "حاول مرة أخرى"], "No products found": ["Ürün bulunamadı", "لم يتم العثور على منتجات"], "Try another search term.": ["Başka bir arama terimi deneyin.", "جرّب عبارة بحث أخرى."],
        "Provider": ["Sağlayıcı", "مقدم الخدمة"],
        "Provider not specified": ["Sağlayıcı belirtilmemiş", "لم يتم تحديد مقدم الخدمة"],
        "Financial service": ["Finansal hizmet", "خدمة مالية"],
        "RECORDED PRICE / FEE": ["KAYDEDİLEN FİYAT / ÜCRET", "السعر / الرسوم المسجلة"],
        "OBSERVATION DATE": ["GÖZLEM TARİHİ", "تاريخ الرصد"],
        "Not recorded": ["Kaydedilmedi", "غير مسجل"],
        " financial records": [" finansal kayıt", " سجل مالي"],
        " financial records shown": [" finansal kayıt gösteriliyor", " سجل مالي معروض"],
        "Loading financial records…": ["Finansal kayıtlar yükleniyor…", "جارٍ تحميل السجلات المالية…"],
        "No financial records found": ["Finansal kayıt bulunamadı", "لم يتم العثور على سجلات مالية"],
        "No insurance or banking records were found for this category.": ["Bu kategoride sigorta veya bankacılık kaydı bulunamadı.", "لم يتم العثور على سجلات تأمين أو مصرفية ضمن هذه الفئة."],
        "Insurance & Finance": ["Sigorta ve Finans", "التأمين والتمويل"],
        "Insurance": ["Sigorta", "التأمين"],
        "Banking Services": ["Bankacılık Hizmetleri", "الخدمات المصرفية"],
        "Money Transfer Fees": ["Para Transferi Ücretleri", "رسوم تحويل الأموال"],
        "Other Banking Fees": ["Diğer Bankacılık Ücretleri", "رسوم مصرفية أخرى"],
        "Credit Card Annual Fees": ["Kredi Kartı Yıllık Aidatları", "الرسوم السنوية للبطاقات الائتمانية"],
        "Product comparison": ["Ürün karşılaştırması", "مقارنة المنتجات"], "Loading product information…": ["Ürün bilgileri yükleniyor…", "جارٍ تحميل معلومات المنتج…"],
        "Product information unavailable": ["Ürün bilgileri kullanılamıyor", "معلومات المنتج غير متاحة"], "We couldn't load this product.": ["Bu ürün yüklenemedi.", "تعذر تحميل هذا المنتج."],
        "No product was selected. Return to the products page and choose a product.": ["Ürün seçilmedi. Ürünler sayfasına dönüp bir ürün seçin.", "لم يتم اختيار منتج. عُد إلى صفحة المنتجات واختر منتجًا."],
        "Browse products": ["Ürünlere Göz At", "تصفح المنتجات"], "COMPARE RETAILERS": ["MAĞAZALARI KARŞILAŞTIR", "قارن المتاجر"], "Available offers": ["Mevcut teklifler", "العروض المتاحة"],
        "Lowest price first": ["Önce en düşük fiyat", "الأقل سعرًا أولًا"], "Highest price first": ["Önce en yüksek fiyat", "الأعلى سعرًا أولًا"], "Sort retailer offers": ["Mağaza tekliflerini sırala", "ترتيب عروض المتاجر"],
        "No offers available": ["Teklif bulunamadı", "لا توجد عروض متاحة"], "There are currently no retailer offers for this product.": ["Bu ürün için şu anda mağaza teklifi yok.", "لا توجد حاليًا عروض من المتاجر لهذا المنتج."],
        "Prices show the latest recorded observations. Check the retailer for current availability.": ["Fiyatlar kaydedilen son gözlemleri gösterir. Güncel stok durumu için mağazayı kontrol edin.", "تعرض الأسعار أحدث البيانات المسجلة. تحقق من المتجر لمعرفة التوفر الحالي."],
        "Price unavailable": ["Fiyat bilgisi yok", "السعر غير متاح"], "Product image preview": ["Ürün görseli önizlemesi", "معاينة صورة المنتج"],
        "Enlarge product image": ["Ürün görselini büyüt", "تكبير صورة المنتج"],
        "Close image preview": ["Görsel önizlemesini kapat", "إغلاق معاينة الصورة"],
        "Product image": ["Ürün görseli", "صورة المنتج"], "Product": ["Ürün", "منتج"], "Unnamed product": ["Adsız ürün", "منتج بلا اسم"],
        "Brand: ": ["Marka: ", "العلامة التجارية: "], "Brand not specified": ["Marka belirtilmemiş", "العلامة التجارية غير محددة"], "Model: ": ["Model: ", "الطراز: "], "Variant: ": ["Varyant: ", "النوع: "],
        "Latest recorded price": ["Kaydedilen son fiyat", "أحدث سعر مسجل"], " offer": [" teklif", " عرض"], " offers": [" teklif", " عروض"], " from ": [" mağazadan ", " من "], " seller": [" satıcı", " متجر"], " sellers": [" satıcı", " متجر"], "Compare sellers →": ["Satıcıları Karşılaştır →", "قارن البائعين ←"],
        "Availability confirmed": ["Stok durumu doğrulandı", "التوفر مؤكد"], "Out of stock": ["Stokta yok", "غير متوفر"], "Availability unknown": ["Stok durumu bilinmiyor", "التوفر غير معروف"],
        "LOWEST RECORDED": ["EN DÜŞÜK KAYITLI", "أقل سعر مسجل"], "RECORDED OFFER": ["KAYITLI TEKLİF", "عرض مسجل"], "Recorded ": ["Kayıt tarihi: ", "تاريخ التسجيل: "], "Visit retailer": ["Mağazaya Git", "زيارة المتجر"],
        "Category": ["Kategori", "الفئة"], "Model": ["Model", "الطراز"], "Variant": ["Varyant", "النوع"], "retailer offers found": ["mağaza teklifi bulundu", "عرض من المتاجر"], "offer": ["teklif", "عرض"], "offers": ["teklif", "عروض"], "Product categories": ["Ürün kategorileri", "فئات المنتجات"], "Close category menu": ["Kategori menüsünü kapat", "إغلاق قائمة الفئات"], "Show ": ["Göster: ", "عرض "], "Hide ": ["Gizle: ", "إخفاء "], " subcategories": [" alt kategorileri", " فئات فرعية"],
        "Showing the verified 88-category hierarchy from the supplied database snapshot. The live category service is unavailable.": ["Doğrulanmış 88 kategorili veritabanı hiyerarşisi gösteriliyor. Canlı kategori hizmeti kullanılamıyor.", "يتم عرض التسلسل الهرمي الموثق المكوّن من 88 فئة. خدمة الفئات المباشرة غير متاحة."],
        "Sign in": ["Giriş Yap", "تسجيل الدخول"], "Register": ["Kayıt Ol", "إنشاء حساب"], "Favorites": ["Favoriler", "المفضلة"],
        "Price alerts": ["Fiyat alarmları", "تنبيهات الأسعار"],
        "Log out": ["Çıkış yap", "تسجيل الخروج"],
        "Email address": ["E-posta adresi", "البريد الإلكتروني"],
        "Password": ["Şifre", "كلمة المرور"],
        "Email me about product updates": ["Ürün güncellemeleri hakkında e-posta gönder", "أرسل لي تحديثات المنتجات عبر البريد الإلكتروني"],
        "Secure sign-in is not available yet.": ["Güvenli giriş henüz kullanılamıyor.", "تسجيل الدخول الآمن غير متاح بعد."],
        "Authentication has not been enabled for this deployment yet.": ["Bu dağıtımda kimlik doğrulama henüz etkinleştirilmedi.", "لم يتم تفعيل المصادقة لهذا النشر بعد."],
        "Sign-in requires both the website and API to use HTTPS.": ["Giriş için hem web sitesinin hem API'nin HTTPS kullanması gerekir.", "يتطلب تسجيل الدخول استخدام HTTPS في الموقع وواجهة API."],
        "Registration is not enabled for this deployment yet.": ["Bu dağıtımda kayıt henüz etkinleştirilmedi.", "لم يتم تفعيل التسجيل لهذا النشر بعد."],
        "Passwords must be between 15 and 128 characters.": ["Şifre 15 ile 128 karakter arasında olmalıdır.", "يجب أن تتراوح كلمة المرور بين 15 و128 حرفًا."],
        "Account created. Please sign in.": ["Hesabınız oluşturuldu. Lütfen giriş yapın.", "تم إنشاء الحساب. يرجى تسجيل الدخول."],
        "Don't have an account?": ["Hesabınız yok mu?", "ليس لديك حساب؟"],
        "Already have an account?": ["Zaten hesabınız var mı?", "لديك حساب بالفعل؟"],
        "Create your Fiyatto account": ["Fiyatto hesabınızı oluşturun", "أنشئ حساب Fiyatto"],
        "Welcome back": ["Tekrar hoş geldiniz", "مرحبًا بعودتك"],
        "Set price alert": ["Fiyat alarmı kur", "إعداد تنبيه سعر"],
        "Target price": ["Hedef fiyat", "السعر المستهدف"],
        "Watch": ["Takip et", "متابعة"],
        "Lowest price for this product": ["Bu ürünün en düşük fiyatı", "أقل سعر لهذا المنتج"],
        "Create alert": ["Alarm oluştur", "إنشاء تنبيه"],
        "Price alerts are evaluated against recorded observations. Email delivery is not available yet.": ["Fiyat alarmları kaydedilmiş fiyat gözlemlerine göre değerlendirilir. E-posta bildirimi henüz kullanılamıyor.", "يتم تقييم تنبيهات الأسعار وفق الأسعار المسجلة. إرسال التنبيهات عبر البريد الإلكتروني غير متاح بعد."],
        "No price alerts yet": ["Henüz fiyat alarmınız yok", "لا توجد تنبيهات أسعار بعد"],
        "Sign in to manage your price alerts": ["Fiyat alarmlarınızı yönetmek için giriş yapın", "سجل الدخول لإدارة تنبيهات الأسعار"],
        "Sign in to see your favorites": ["Favorilerinizi görmek için giriş yapın", "سجل الدخول لرؤية المفضلة"],
        "Pause alert": ["Alarmı duraklat", "إيقاف التنبيه مؤقتًا"],
        "Resume alert": ["Alarmı sürdür", "استئناف التنبيه"],
        "Delete alert": ["Alarmı sil", "حذف التنبيه"],
        "Triggered": ["Tetiklendi", "تم التفعيل"],
        "Active": ["Aktif", "نشط"],
        "Paused": ["Duraklatıldı", "متوقف مؤقتًا"],
        "Observed price": ["Gözlemlenen fiyat", "السعر المرصود"],
        "Target": ["Hedef", "الهدف"],
        "Account": ["Hesap", "الحساب"],
        "Secure connection required": ["Güvenli bağlantı gerekli", "يلزم اتصال آمن"],

        "My brochure tracking list": ["Broşür Takip Listem", "قائمة متابعة الكتيبات"], "Coming soon": ["Çok yakında", "قريبًا"],
        "Sign in is not available yet.": ["Giriş yapma özelliği henüz kullanılamıyor.", "تسجيل الدخول غير متاح بعد."], "Registration is not available yet.": ["Kayıt özelliği henüz kullanılamıyor.", "إنشاء الحساب غير متاح بعد."],
        "Brochure tracking is not available yet.": ["Broşür takibi henüz kullanılamıyor.", "متابعة الكتيبات غير متاحة بعد."], "Account menu": ["Hesap menüsü", "قائمة الحساب"], "Choose language": ["Dil seçin", "اختر اللغة"], "Language": ["Dil", "اللغة"],
        "My favorites": ["Favorilerim", "مفضلتي"], "Your favorite products, saved in this browser.": ["Bu tarayıcıda kaydettiğiniz favori ürünler.", "منتجاتك المفضلة المحفوظة في هذا المتصفح."],
        "No favorites yet": ["Henüz favoriniz yok", "لا توجد منتجات مفضلة بعد"], "Save products with the heart button and they will appear here.": ["Kalp düğmesiyle ürünleri kaydedin; burada görünürler.", "احفظ المنتجات بزر القلب وستظهر هنا."],
        "Remove favorite": ["Favorilerden kaldır", "إزالة من المفضلة"], "Add to favorites": ["Favorilere ekle", "أضف إلى المفضلة"], "Favorite could not be updated. Please try again.": ["Favori güncellenemedi. Lütfen tekrar deneyin.", "تعذر تحديث المفضلة. حاول مرة أخرى."],
        "Loading favorites…": ["Favoriler yükleniyor…", "جارٍ تحميل المفضلة…"], "Favorites could not be loaded.": ["Favoriler yüklenemedi.", "تعذر تحميل المفضلة."], "Back to shopping": ["Alışverişe Dön", "العودة للتسوق"],
        "Favorites are unavailable because the server still expects the legacy user_id parameter.": ["Sunucu hâlâ eski user_id parametresini beklediği için favoriler kullanılamıyor.", "المفضلة غير متاحة لأن الخادم لا يزال يتوقع معامل user_id القديم."],
        "product": ["Ürün", "منتج"], " product": [" ürün", " منتج"], " products": [" ürün", " منتجات"], " from ": [" mağazadan ", " من "], " found · showing ": [" bulundu · gösterilen: ", " تم العثور عليها · المعروض: "], " products shown": [" ürün gösteriliyor", " منتج معروض"],
        "PRICE COMPARISON ACROSS TÜRKİYE": ["TÜRKİYE'DE FİYAT KARŞILAŞTIRMASI", "مقارنة الأسعار في تركيا"],
        "Compare prices.": ["Fiyatları karşılaştırın.", "قارن الأسعار."],
        "Choose with confidence.": ["Güvenle seçim yapın.", "اختر بثقة."],
        "Search products across different retailers in Türkiye and compare their latest recorded offers before you buy.": ["Türkiye'deki farklı mağazalarda ürün arayın ve satın almadan önce en son kaydedilen teklifleri karşılaştırın.", "ابحث عن المنتجات لدى متاجر مختلفة في تركيا وقارن أحدث العروض المسجلة قبل الشراء."],
        "Retailer offers": ["Mağaza teklifleri", "عروض المتاجر"],
        "Recorded prices": ["Kaydedilen fiyatlar", "الأسعار المسجلة"],
        "Links to stores": ["Mağaza bağlantıları", "روابط المتاجر"],
        "Prices are recorded observations. Check the retailer for the latest price.": ["Fiyatlar kaydedilmiş gözlemlerdir. En güncel fiyat için mağazayı kontrol edin.", "الأسعار هي بيانات مسجلة. تحقق من المتجر لمعرفة أحدث سعر."],
        "PRODUCT CATALOGUE": ["ÜRÜN KATALOĞU", "كتالوج المنتجات"],
        "Products in our catalogue.": ["Kataloğumuzdaki ürünler.", "المنتجات في كتالوجنا."],
        "Browse a selection of products currently listed on Fiyatto.": ["Fiyatto'te şu anda listelenen ürünlerden bir seçkiye göz atın.", "تصفح مجموعة من المنتجات المدرجة حاليًا في Fiyatto."],
        "See all products →": ["Tüm ürünleri görün →", "عرض جميع المنتجات ←"],
        "No products are currently listed.": ["Şu anda listelenen ürün yok.", "لا توجد منتجات مدرجة حاليًا."],
        "The product catalogue is temporarily unavailable.": ["Ürün kataloğuna şu anda ulaşılamıyor.", "كتالوج المنتجات غير متاح مؤقتًا."],
        "HOW IT WORKS": ["NASIL ÇALIŞIR", "كيف يعمل"],
        "A clearer way to compare.": ["Karşılaştırmanın daha kolay yolu.", "طريقة أوضح للمقارنة."],
        "Three simple steps from your search to the retailer.": ["Aramanızdan mağazaya kadar üç kolay adım.", "ثلاث خطوات بسيطة من البحث إلى المتجر."],
        "Search for a product": ["Bir ürün arayın", "ابحث عن منتج"],
        "Find an item by name or browse the product categories.": ["Bir ürünü adına göre bulun veya ürün kategorilerine göz atın.", "اعثر على منتج باسمه أو تصفح فئات المنتجات."],
        "Compare recorded offers": ["Kaydedilen teklifleri karşılaştırın", "قارن العروض المسجلة"],
        "Review available retailer offers and their latest recorded prices.": ["Mevcut mağaza tekliflerini ve en son kaydedilen fiyatlarını inceleyin.", "راجع عروض المتاجر المتاحة وأحدث أسعارها المسجلة."],
        "Open the retailer page": ["Mağaza sayfasını açın", "افتح صفحة المتجر"],
        "Continue to the store to check the current price and product details.": ["Güncel fiyatı ve ürün ayrıntılarını kontrol etmek için mağazaya geçin.", "انتقل إلى المتجر للتحقق من السعر الحالي وتفاصيل المنتج."],
        "Page number": ["Sayfa numarası", "رقم الصفحة"],
        "Go to page": ["Sayfaya git", "انتقل إلى الصفحة"],
        "Go": ["Git", "انتقل"],
        "Enter a valid page number within the available range.": ["Lütfen mevcut aralıkta geçerli bir sayfa numarası girin.", "يرجى إدخال رقم صفحة صالح ضمن النطاق المتاح."],
        "DISCOVER VALUE ACROSS TÜRKİYE": ["TÜRKİYE'DE DEĞERİ KEŞFEDİN", "اكتشف القيمة في تركيا"],
        "Find it. Compare it.": ["Arayın. Karşılaştırın.", "ابحث. قارن."],
        "Buy it smarter.": ["Daha akıllıca satın alın.", "اشترِ بذكاء أكبر."],
        "Search products from different retailers, compare their latest recorded prices, and decide where to shop.": ["Farklı mağazalardaki ürünleri arayın, en son kaydedilen fiyatları karşılaştırın ve nereden alışveriş yapacağınıza karar verin.", "ابحث عن المنتجات لدى متاجر مختلفة، وقارن أحدث الأسعار المسجلة، وحدد المتجر المناسب لك."],
        "Search products": ["Ürün ara", "ابحث عن المنتجات"],
        "Compare retailer offers": ["Mağaza tekliflerini karşılaştırın", "قارن عروض المتاجر"],
        "See recorded prices": ["Kaydedilen fiyatları görün", "اطلع على الأسعار المسجلة"],
        "Visit the store directly": ["Doğrudan mağazaya gidin", "انتقل إلى المتجر مباشرة"],
        "THE FIYATTO WAY": ["FIYATTO YÖNTEMİ", "طريقة FIYATTO"],
        "One product.": ["Tek ürün.", "منتج واحد."],
        "More ways to compare.": ["Daha fazla karşılaştırma seçeneği.", "طرق أكثر للمقارنة."],
        "Search": ["Ara", "بحث"],
        "Find the product you want.": ["Aradığınız ürünü bulun.", "اعثر على المنتج الذي تريده."],
        "Review offers side by side.": ["Teklifleri yan yana inceleyin.", "راجع العروض جنبًا إلى جنب."],
        "Continue to the retailer.": ["Satıcıya geçin.", "تابع إلى المتجر."],
        "Browse the catalogue": ["Kataloğa göz atın", "تصفح الكتالوج"],
        "FIND YOUR NEXT BUY": ["SIRADAKİ ÜRÜNÜNÜZÜ BULUN", "اعثر على مشترياتك التالية"],
        "What are you shopping for?": ["Ne arıyorsunuz?", "ما الذي تبحث عنه؟"],
        "All products": ["Tüm ürünler", "كل المنتجات"],
        "Phones, computers and tech": ["Telefon, bilgisayar ve teknoloji", "الهواتف والحواسيب والتقنية"],
        "Appliances and everyday home": ["Ev aletleri ve günlük ihtiyaçlar", "الأجهزة المنزلية والاحتياجات اليومية"],
        "Clothing, shoes and more": ["Giyim, ayakkabı ve daha fazlası", "الملابس والأحذية والمزيد"],
        "Food and daily essentials": ["Gıda ve günlük ihtiyaçlar", "الطعام والاحتياجات اليومية"],
        "Beauty and personal care": ["Güzellik ve kişisel bakım", "الجمال والعناية الشخصية"],
        "Sports, books and leisure": ["Spor, kitap ve eğlence", "الرياضة والكتب والترفيه"],
        "PRICE WATCH": ["FİYAT TAKİBİ", "متابعة الأسعار"],
        "Lowest recorded prices": ["En düşük kaydedilen fiyatlar", "أقل الأسعار المسجلة"],
        "Products ordered by their lowest recorded price in the catalogue.": ["Katalogdaki ürünler en düşük kaydedilen fiyatlarına göre sıralanır.", "المنتجات مرتبة حسب أقل سعر مسجل لها في الكتالوج."],
        "Explore products": ["Ürünleri keşfedin", "استكشف المنتجات"],
        "Loading products…": ["Ürünler yükleniyor…", "جارٍ تحميل المنتجات…"],
        "COMPARE BEFORE YOU BUY": ["SATIN ALMADAN ÖNCE KARŞILAŞTIRIN", "قارن قبل الشراء"],
        "A better purchase starts with a better comparison.": ["İyi bir alışveriş, iyi bir karşılaştırmayla başlar.", "الشراء الأفضل يبدأ بمقارنة أفضل."],
        "See product details, retailer options and the latest price observations together. Then check the retailer for the current offer.": ["Ürün ayrıntılarını, mağaza seçeneklerini ve en son fiyat gözlemlerini bir arada görün. Ardından güncel teklif için mağazayı kontrol edin.", "اطلع على تفاصيل المنتج وخيارات المتاجر وأحدث الأسعار المسجلة معًا. ثم تحقق من المتجر لمعرفة العرض الحالي."],
        "Start comparing": ["Karşılaştırmaya başlayın", "ابدأ المقارنة"],

        "MORE CHOICE, SIDE BY SIDE": ["DAHA FAZLA SEÇENEK, YAN YANA", "خيارات أكثر جنبًا إلى جنب"],
        "Compare across retailers": ["Mağazaları karşılaştırın", "قارن بين المتاجر"],
        "Products with offers from more than one retailer.": ["Birden fazla mağazada teklifi bulunan ürünler.", "منتجات لها عروض لدى أكثر من متجر."],
        "Finding products…": ["Ürünler aranıyor…", "جارٍ البحث عن المنتجات…"],
        "No products with multiple retailer offers were found in this selection.": ["Bu seçimde birden fazla mağaza teklifi bulunan ürün bulunamadı.", "لم يتم العثور على منتجات بعروض من عدة متاجر ضمن هذه المجموعة."],
        "Some homepage sections could not be loaded.": ["Ana sayfanın bazı bölümleri yüklenemedi.", "تعذر تحميل بعض أقسام الصفحة الرئيسية."],

        "What would you like to buy?": ["Ne satın almak istersiniz?", "ماذا تريد أن تشتري؟"],
        "Compare prices across Türkiye": ["Türkiye genelinde fiyatları karşılaştırın", "قارن الأسعار في تركيا"],
        "Find the best price for what you need.": ["Aradığınız ürün için en iyi fiyatı bulun.", "اعثر على أفضل سعر لما تحتاجه."],
        "Browse products, compare retailer offers and see the latest recorded prices.": ["Ürünlere göz atın, mağaza tekliflerini karşılaştırın ve son kaydedilen fiyatları görün.", "تصفح المنتجات وقارن عروض المتاجر واطلع على أحدث الأسعار المسجلة."],
        "Explore all products": ["Tüm ürünleri keşfedin", "استكشف جميع المنتجات"],
        "Lowest prices": ["En düşük fiyatlar", "أقل الأسعار"],
        "Browse by recorded price": ["Kaydedilen fiyata göre göz atın", "تصفح حسب السعر المسجل"],
        "Explore the full catalogue": ["Tüm kataloğu keşfedin", "استكشف الكتالوج بالكامل"],
        "Technology": ["Teknoloji", "التقنية"],
        "Phones, computers and more": ["Telefonlar, bilgisayarlar ve daha fazlası", "الهواتف والحواسيب والمزيد"],
        "Home & living": ["Ev ve yaşam", "المنزل والمعيشة"],
        "Appliances and everyday home": ["Ev aletleri ve günlük ev ihtiyaçları", "الأجهزة المنزلية واحتياجات البيت"],
        "Fashion": ["Moda", "الأزياء"],
        "Clothing, shoes and accessories": ["Giyim, ayakkabı ve aksesuarlar", "الملابس والأحذية والإكسسوارات"],
        "Groceries": ["Market", "البقالة"],
        "Food and daily essentials": ["Gıda ve günlük ihtiyaçlar", "الطعام والاحتياجات اليومية"],
        "Beauty & care": ["Güzellik ve bakım", "الجمال والعناية"],
        "Personal care and cosmetics": ["Kişisel bakım ve kozmetik", "العناية الشخصية ومستحضرات التجميل"],
        "Sports & leisure": ["Spor ve eğlence", "الرياضة والترفيه"],
        "Books, sport and recreation": ["Kitap, spor ve rekreasyon", "الكتب والرياضة والترفيه"],
        "See all": ["Tümünü gör", "عرض الكل"],
        "Finding products…": ["Ürünler bulunuyor…", "جارٍ العثور على المنتجات…"],
        "Retailers in our catalogue": ["Kataloğumuzdaki mağazalar", "المتاجر في كتالوجنا"],
        "Browse products and compare recorded offers from different stores.": ["Ürünlere göz atın ve farklı mağazalardaki kaydedilmiş teklifleri karşılaştırın.", "تصفح المنتجات وقارن العروض المسجلة من المتاجر المختلفة."],
        "All categories": ["Tüm kategoriler", "كل الفئات"],
"Products worth comparing": ["Karşılaştırmaya değer ürünler","منتجات تستحق المقارنة"],
        "Explore a rotating selection from the catalogue.": ["Katalogdan dönüşümlü bir ürün seçkisini keşfedin.","اكتشف مجموعة متجددة من منتجات الكتالوج."],
        "A CLOSER LOOK": ["YAKINDAN BAKIN","نظرة أقرب"],
        "From the catalogue": ["Katalogdan","من الكتالوج"],
        "Compare offers": ["Teklifleri karşılaştır","قارن العروض"],
        "Product from the catalogue": ["Katalogdan ürün","منتج من الكتالوج"],
        "Featured products are not available right now.": ["Öne çıkan ürünler şu anda mevcut değil.","المنتجات المميزة غير متاحة حاليًا."],
        "Show featured product": ["Öne çıkan ürünü göster","اعرض المنتج المميز"],
        "A MIX FROM THE CATALOGUE": ["KATALOGDAN BİR SEÇKİ","مجموعة من الكتالوج"],
        "Explore products across categories": ["Farklı kategorilerdeki ürünleri keşfet","استكشف المنتجات عبر الفئات"],
        "A changing selection from technology, home, fashion, groceries and more.": ["Teknoloji, ev, moda, market ve daha fazlasından değişen bir seçki.","مجموعة متجددة من التقنية والمنزل والأزياء والبقالة وغيرها."],
        "No products are currently available in this selection.": ["Bu seçkide şu anda ürün bulunmuyor.","لا توجد منتجات متاحة حاليًا ضمن هذه المجموعة."],
        "OUR SHOPPING NETWORK": ["ALIŞVERİŞ AĞIMIZ","شبكة المتاجر لدينا"],
        "Retailers on Fiyatto": ["Fiyatto mağazaları","المتاجر على Fiyatto"],
        "Move through the stores in our catalogue and compare their offers.": ["Kataloğumuzdaki mağazalara göz atın ve tekliflerini karşılaştırın.","تصفح المتاجر في كتالوجنا وقارن عروضها."],
        "Loading retailer logos…": ["Mağaza logoları yükleniyor…","جارٍ تحميل شعارات المتاجر…"],
        "Retailer logos are not available right now.": ["Mağaza logoları şu anda mevcut değil.","شعارات المتاجر غير متاحة حاليًا."],
        "Retailer logos could not be loaded.": ["Mağaza logoları yüklenemedi.","تعذر تحميل شعارات المتاجر."],
        "Scroll retailer logos left": ["Mağaza logolarını sola kaydır","مرر شعارات المتاجر إلى اليسار"],
        "Scroll retailer logos right": ["Mağaza logolarını sağa kaydır","مرر شعارات المتاجر إلى اليمين"],
        "Previous featured product": ["Önceki öne çıkan ürün","المنتج المميز السابق"],
        "Next featured product": ["Sonraki öne çıkan ürün","المنتج المميز التالي"],
        "TODAY'S PICKS": ["BUGÜNÜN SEÇKİSİ","اختيارات اليوم"],
        "Don't pay more than you need to. Compare the latest recorded offers before you buy.": ["Gereğinden fazla ödemeyin. Satın almadan önce en son kaydedilen teklifleri karşılaştırın.","لا تدفع أكثر مما يلزم. قارن أحدث الأسعار المسجلة قبل الشراء."],
        "See all products": ["Tüm ürünleri gör","عرض جميع المنتجات"],
        "SAVE": ["TASARRUF","وفّر"],
        "Compared with the next-lowest retailer using latest recorded prices.": ["En son kaydedilen fiyatlara göre bir sonraki en düşük mağaza teklifiyle karşılaştırılır.","مقارنةً بالعرض التالي الأقل سعرًا وفق أحدث الأسعار المسجلة."],
        "WINTER & CHRISTMAS EDIT": ["KIŞ VE YILBAŞI SEÇKİSİ","مجموعة الشتاء والكريسماس"],
        "Make the season warmer.": ["Mevsimi daha sıcak karşılayın.","اجعل هذا الموسم أكثر دفئًا."],
        "Winter layers and cosy home picks, brought together from the catalogue.": ["Katalogdan kışlık giysiler ve ev konforu ürünleri bir araya getirildi.","تشكيلة من الملابس الشتوية ومنتجات المنزل المريحة من الكتالوج."],
        "Explore winter picks": ["Kış seçkisini keşfet","اكتشف اختيارات الشتاء"],
        "Finding winter picks…": ["Kış ürünleri bulunuyor…","جارٍ العثور على منتجات الشتاء…"],
        "Seasonal products are not available in the catalogue right now.": ["Katalogda şu anda mevsimlik ürün bulunmuyor.","لا توجد منتجات موسمية في الكتالوج حاليًا."],
        "WINTER FAVOURITES": ["KIŞ FAVORİLERİ","اختيارات الشتاء"],
        "Ready for colder days?": ["Soğuk günlere hazır mısınız?","هل أنتم مستعدون للأيام الباردة؟"],
        "Winter footwear, warm layers and cosy home essentials.": ["Kışlık ayakkabılar, sıcak tutan giysiler ve konforlu ev ürünleri.","أحذية شتوية وملابس دافئة ومستلزمات منزلية مريحة."],
        "Shop winter picks": ["Kış ürünlerini keşfet","تسوق اختيارات الشتاء"],
        "Winter products are not currently available in the catalogue.": ["Katalogda şu anda kış ürünleri bulunmuyor.","لا تتوفر منتجات شتوية في الكتالوج حاليًا."],
        "Products from": ["Ürünler:","المنتجات من"],
        "Browse products from": ["Şu mağazanın ürünlerine göz at:","تصفح منتجات المتجر"],
        "WINTER & CHRISTMAS FINDS": ["KIŞ VE YILBAŞI SEÇKİSİ","اختيارات الشتاء والكريسماس"],
        "A little more magic for winter.": ["Kışa biraz daha renk katın.","أضف لمسة من سحر الشتاء."],
        "Jackets, boots, board games, festive lighting and thoughtful New Year finds — all from our catalogue.": ["Montlar, botlar, kutu oyunları, yılbaşı ışıkları ve yeni yıl ürünleri — hepsi kataloğumuzdan.","معاطف وأحذية وألعاب طاولة وإضاءة احتفالية واختيارات للعام الجديد — كلها من كتالوجنا."],
        "Explore seasonal finds": ["Sezonluk ürünleri keşfet","اكتشف المنتجات الموسمية"],
        "ABOUT FIYATTO": ["FIYATTO HAKKINDA","عن FIYATTO"],
        "A clearer way to compare before you buy.": ["Satın almadan önce karşılaştırmanın daha kolay yolu.","طريقة أوضح للمقارنة قبل الشراء."],
        "Fiyatto brings products and recorded offers from different retailers into one place. Browse the catalogue, compare available sellers and continue to the store that works for you.": ["Fiyatto, farklı mağazalardaki ürünleri ve kaydedilmiş teklifleri tek yerde toplar. Kataloğa göz atın, satıcıları karşılaştırın ve size uygun mağazaya geçin.","يجمع Fiyatto المنتجات والعروض المسجلة من متاجر مختلفة في مكان واحد. تصفح الكتالوج وقارن البائعين ثم انتقل إلى المتجر المناسب لك."],
        "One place to explore": ["Keşfetmek için tek yer","مكان واحد للاستكشاف"],
        "Discover products across everyday categories without jumping between store websites.": ["Mağazalar arasında dolaşmadan farklı kategorilerdeki ürünleri keşfedin.","اكتشف المنتجات عبر الفئات اليومية دون التنقل بين مواقع المتاجر."],
        "More context, side by side": ["Yan yana daha fazla bilgi","معلومات أوضح جنبًا إلى جنب"],
        "Compare retailer offers and see how the recorded prices differ.": ["Mağaza tekliflerini karşılaştırın ve kaydedilen fiyat farklarını görün.","قارن عروض المتاجر وشاهد اختلاف الأسعار المسجلة."],
        "Your choice, your store": ["Seçim sizin, mağaza sizin","اختيارك ومتجرك"],
        "Choose an offer and continue directly to the retailer when you're ready.": ["Bir teklifi seçin ve hazır olduğunuzda doğrudan mağazaya geçin.","اختر عرضًا وانتقل مباشرةً إلى المتجر عندما تكون مستعدًا."],
        "Prices shown are the latest recorded observations available to Fiyatto. Retailer prices and availability may change.": ["Gösterilen fiyatlar Fiyatto'te bulunan en son kaydedilmiş gözlemlerdir. Mağaza fiyatları ve stok durumu değişebilir.","الأسعار المعروضة هي أحدث الأسعار المسجلة المتاحة لدى Fiyatto. قد تتغير الأسعار والتوافر لدى المتاجر."],
        "Explore": ["Keşfet","استكشف"],
        "Popular categories": ["Popüler kategoriler","الفئات الشائعة"],
        "Shop by retailer": ["Mağazaya göre alışveriş","تسوق حسب المتجر"],
        "Cookie settings": ["Çerez ayarları","إعدادات ملفات تعريف الارتباط"],
        "Your privacy, your choice": ["Gizliliğiniz, sizin seçiminiz","خصوصيتك، اختيارك"],
        "Fiyatto uses essential browser storage to remember your choices and keep the site working. Optional analytics are off unless you choose to allow them.": ["Fiyatto, tercihlerinizi hatırlamak ve siteyi çalışır tutmak için gerekli tarayıcı depolamasını kullanır. İsteğe bağlı analiz çerezleri siz izin vermedikçe kapalıdır.","يستخدم Fiyatto التخزين الأساسي في المتصفح لتذكر اختياراتك وتشغيل الموقع. التحليلات الاختيارية متوقفة ما لم تختر تفعيلها."],
        "Cookie policy": ["Çerez politikası","سياسة ملفات تعريف الارتباط"],
        "Settings": ["Ayarlar","الإعدادات"],
        "Reject optional": ["İsteğe bağlı olanları reddet","رفض الاختياري"],
        "Reject (optional)": ["Reddet (isteğe bağlı)","رفض (اختياري)"],
        "Accept all": ["Tümünü kabul et","قبول الكل"],
        "Essential storage": ["Gerekli depolama","التخزين الأساسي"],
        "Always active": ["Her zaman etkin","نشط دائمًا"],
        "Optional analytics": ["İsteğe bağlı analiz","التحليلات الاختيارية"],
        "Save choices": ["Seçimleri kaydet","حفظ الاختيارات"],
        "Allow optional analytics": ["İsteğe bağlı analizlere izin ver","السماح بالتحليلات الاختيارية"],
        "Browse products from": ["Şu mağazanın ürünlerine göz at:","تصفح منتجات المتجر"],
        "Cookie & browser storage choices": ["Çerez ve tarayıcı depolama tercihleri","خيارات ملفات تعريف الارتباط وتخزين المتصفح"],
        "Essential browser storage": ["Gerekli tarayıcı depolaması","التخزين الأساسي في المتصفح"],
        "Fiyatto uses essential browser storage for site preferences and a short-lived product cache. These functions help the site remember your choices and load catalogue pages more smoothly.": ["Fiyatto, site tercihleri ve kısa süreli ürün önbelleği için gerekli tarayıcı depolamasını kullanır. Bu işlevler seçimlerinizi hatırlamaya ve katalog sayfalarının daha akıcı yüklenmesine yardımcı olur.","يستخدم Fiyatto التخزين الأساسي في المتصفح لتفضيلات الموقع وذاكرة مؤقتة قصيرة الأجل للمنتجات. تساعد هذه الوظائف الموقع على تذكر اختياراتك وتحميل صفحات الكتالوج بسلاسة أكبر."],
        "No third-party analytics or advertising scripts are currently loaded. If optional analytics are introduced later, they will only run when you allow them.": ["Şu anda üçüncü taraf analiz veya reklam komut dosyaları yüklenmemektedir. İleride isteğe bağlı analiz hizmetleri eklenirse yalnızca izin verdiğinizde çalışırlar.","لا يتم حاليًا تحميل أي نصوص برمجية للتحليلات أو الإعلانات من جهات خارجية. وإذا أُضيفت تحليلات اختيارية لاحقًا، فلن تعمل إلا عند السماح بها."],
        "Change your choice": ["Tercihinizi değiştirin","غيّر اختيارك"],
        "Use the Cookie settings button below to reopen your preferences at any time.": ["Tercihlerinizi istediğiniz zaman yeniden açmak için aşağıdaki Çerez ayarları düğmesini kullanın.","استخدم زر إعدادات ملفات تعريف الارتباط أدناه لإعادة فتح تفضيلاتك في أي وقت."],
        "Back to Fiyatto": ["Fiyatto'e dön","العودة إلى Fiyatto"],
        "OR": ["VEYA","أو"],
        "Continue with Google": ["Google ile devam et","المتابعة باستخدام Google"],
        "Loading Google sign-in…": ["Google ile giriş yükleniyor…","جارٍ تحميل تسجيل الدخول عبر Google…"],
        "Google sign-in could not be completed. Please try again.": ["Google ile giriş tamamlanamadı. Lütfen tekrar deneyin.","تعذر إكمال تسجيل الدخول عبر Google. يرجى المحاولة مرة أخرى."],
        "Google sign-in is not enabled for this deployment yet.": ["Google ile giriş bu dağıtımda henüz etkin değil.","تسجيل الدخول عبر Google غير مفعل في هذا النشر بعد."],
        "Google sign-in is temporarily unavailable. Please try again.": ["Google ile giriş şu anda kullanılamıyor. Lütfen tekrar deneyin.","تسجيل الدخول عبر Google غير متاح مؤقتًا. يرجى المحاولة مرة أخرى."]
    };
    const langs = { tr: 0, en: -1, ar: 1 };
    const supported = Object.keys(langs);
    const categoryNames = {"89":["Kişisel Bakım ve Diğer Hizmetler","العناية الشخصية والخدمات الأخرى"],"90":["Sigorta ve Finans","التأمين والتمويل"],"91":["Restoranlar ve Konaklama","المطاعم والإقامة"],"92":["Eğitim","التعليم"],"93":["Spor, Rekreasyon ve Kültür","الرياضة والترفيه والثقافة"],"94":["Elektronik ve İletişim","الإلكترونيات والاتصالات"],"95":["Araçlar ve Ulaşım","المركبات والنقل"],"96":["Sağlık","الصحة"],"97":["Ev ve Yaşam","المنزل والمعيشة"],"98":["Konut ve Faturalar","السكن والمرافق"],"99":["Moda","الأزياء"],"100":["Alkol ve Tütün","الكحول والتبغ"],"101":["Market","البقالة"],"102":["Güzellik ve Kişisel Bakım","الجمال والعناية الشخصية"],"103":["Bankacılık Hizmetleri","الخدمات المصرفية"],"104":["Sigorta","التأمين"],"105":["Konaklama","الإقامة"],"106":["Restoranlar","المطاعم"],"107":["Yükseköğretim","التعليم العالي"],"108":["Ortaöğretim","التعليم الثانوي"],"109":["İlköğretim ve Erken Eğitim","التعليم الابتدائي والتعليم المبكر"],"110":["Paket Tatiller","العطلات الشاملة"],"111":["Kitap ve Kırtasiye","الكتب والقرطاسية"],"112":["Kültür Hizmetleri","الخدمات الثقافية"],"113":["Eğlence Hizmetleri","الخدمات الترفيهية"],"114":["Evcil Hayvanlar ve Bahçe","الحيوانات الأليفة والحدائق"],"115":["Eğlence Ürünleri","السلع الترفيهية"],"116":["İletişim Hizmetleri","خدمات الاتصالات"],"117":["Aksesuarlar","الملحقات"],"118":["Ses ve Görüntü","الصوت والصورة"],"119":["Bilgisayar Çevre Birimleri","ملحقات الحاسوب"],"120":["Bilgisayarlar ve Tabletler","الحواسيب والأجهزة اللوحية"],"121":["Cep Telefonları","الهواتف المحمولة"],"122":["Bisikletler","الدراجات الهوائية"],"123":["Motosikletler","الدراجات النارية"],"124":["Otomobiller","السيارات"],"125":["Ayakta Tedavi Hizmetleri","خدمات العيادات الخارجية"],"126":["İlaçlar ve Sağlık Ürünleri","الأدوية والمنتجات الصحية"],"127":["Ev Bakımı","صيانة المنزل"],"128":["Ev Aletleri","الأجهزة المنزلية"],"129":["Ev Tekstili","المنسوجات المنزلية"],"130":["Mobilya","الأثاث"],"131":["Enerji ve Yakıt","الطاقة والوقود"],"132":["Kira","الإيجار"],"133":["Ayakkabı","الأحذية"],"134":["Giyim","الملابس"],"135":["Tütün","التبغ"],"136":["Alkollü İçecekler","المشروبات الكحولية"],"137":["Alkolsüz İçecekler","المشروبات غير الكحولية"],"138":["Gıda","الأغذية"],"139":["Kişisel Bakım Aletleri","أجهزة العناية الشخصية"],"140":["Ağız Bakımı","العناية بالفم"],"141":["Güneş Bakımı","الوقاية من الشمس"],"142":["Saç Bakımı","العناية بالشعر"],"143":["Deodorantlar","مزيلات العرق"],"144":["Parfümler","العطور"],"145":["Kozmetik","مستحضرات التجميل"],"146":["Para Transferi Ücretleri","رسوم تحويل الأموال"],"147":["Diğer Bankacılık Ücretleri","الرسوم المصرفية الأخرى"],"148":["Kredi Kartı Yıllık Ücretleri","الرسوم السنوية لبطاقات الائتمان"],"149":["Üniversite Yurtları","مساكن الطلاب الجامعية"],"150":["Oteller","الفنادق"],"151":["Ses ve Görüntü Ekipmanları","معدات الصوت والفيديو"],"152":["Televizyonlar","أجهزة التلفزيون"],"153":["Tabletler","الأجهزة اللوحية"],"154":["Masaüstü Bilgisayarlar","الحواسيب المكتبية"],"155":["Dizüstü Bilgisayarlar","الحواسيب المحمولة"],"156":["Tuşlu Telefonlar","الهواتف التقليدية"],"157":["Akıllı Telefonlar","الهواتف الذكية"],"158":["İkinci El Otomobiller","السيارات المستعملة"],"159":["Sıfır Otomobiller","السيارات الجديدة"],"160":["Çocuk Ayakkabıları","أحذية الأطفال"],"161":["Kadın Ayakkabıları","أحذية النساء"],"162":["Erkek Ayakkabıları","أحذية الرجال"],"163":["Elbiseler","الفساتين"],"164":["Kadın Pantolonları","سراويل النساء"],"165":["Erkek Pantolonları","سراويل الرجال"],"166":["Kadın Kazakları","كنزات النساء"],"167":["Erkek Kazakları","كنزات الرجال"],"168":["Kadın Gömlekleri","قمصان النساء"],"169":["Erkek Gömlekleri","قمصان الرجال"],"170":["Kadın Tişörtleri","قمصان نسائية قصيرة"],"171":["Erkek Tişörtleri","قمصان رجالية قصيرة"],"172":["Devlet Yurtları","السكن الجامعي الحكومي"],"173":["Özel Yurtlar","السكن الجامعي الخاص"],"174":["Elektrikli Otomobiller","السيارات الكهربائية"],"175":["Hibrit Otomobiller","السيارات الهجينة"],"176":["Benzinli Otomobiller","سيارات البنزين"]};
    function current() {
        const saved = localStorage.getItem("pricematch-language");
        return supported.includes(saved) ? saved : "tr";
    }
    window.pmCategoryName = category => {
        const pair = categoryNames[Number(category?.category_id)];
        const lang = current();
        return pair ? (lang === "tr" ? pair[0] : lang === "ar" ? pair[1] : category?.name) : (category?.name || "");
    };
    window.pmLanguage = current;
    window.pmT = value => {
        const lang = current();
        const pair = strings[value];
        return !pair || lang === "en" ? value : pair[langs[lang]] || value;
    };
    function translateDocument() {
        const lang = current();
        document.documentElement.lang = lang;
        document.documentElement.dir = lang === "ar" ? "rtl" : "ltr";
        document.documentElement.classList.toggle("rtl", lang === "ar");
        document.querySelectorAll("[placeholder]").forEach(el => { el.dataset.pmPlaceholder ||= el.placeholder; el.placeholder = window.pmT(el.dataset.pmPlaceholder); });
        document.querySelectorAll("[aria-label]").forEach(el => { el.dataset.pmAriaLabel ||= el.getAttribute("aria-label"); el.setAttribute("aria-label", window.pmT(el.dataset.pmAriaLabel)); });
        document.querySelectorAll("meta[name='description']").forEach(el => { el.dataset.pmContent ||= el.content; el.content = window.pmT(el.dataset.pmContent); });
        const title = document.querySelector("title");
        if (title) { title.dataset.pmTitle ||= title.textContent; title.textContent = window.pmT(title.dataset.pmTitle); }
        const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
        const nodes = [];
        while (walker.nextNode()) nodes.push(walker.currentNode);
        nodes.forEach(node => {
            if (!node.parentElement?.closest("script,style,option[data-api-name],.api-category-name,.api-source-text")) {
                const value = node.nodeValue;
                const trimmed = value.trim();
                const source = node.__pmOriginal || trimmed.replace(/\s+/g, " ");
                const translated = window.pmT(source);
                if (translated !== source) node.__pmOriginal = source;
                if (translated !== trimmed) node.nodeValue = value.replace(trimmed, translated);
                else if (node.__pmOriginal && lang === "en") node.nodeValue = value.replace(trimmed, node.__pmOriginal);
            }
        });
        document.querySelectorAll(".language-switcher").forEach(select => { select.value = lang; });
        document.dispatchEvent(new CustomEvent("pm:language-change", { detail: { language: lang } }));
    }
    window.pmSetLanguage = lang => {
        if (!supported.includes(lang)) return;
        localStorage.setItem("pricematch-language", lang);
        translateDocument();
    };
    window.pmFormatPrice = (price, currency = "TRY") => {
        if (price === null || price === undefined || price === "") return window.pmT("Price unavailable");
        const n = Number(price);
        return Number.isFinite(n) ? new Intl.NumberFormat(current() === "ar" ? "ar" : current() === "en" ? "en-GB" : "tr-TR", { style: "currency", currency: /^[A-Z]{3}$/.test(currency) ? currency : "TRY", maximumFractionDigits: 2 }).format(n) : String(price);
    };
    function addControls() {
        const navbar = document.querySelector(".navbar");
        if (!navbar) return;
        let controls = navbar.querySelector(".header-controls");
        if (!controls) {
            controls = document.createElement("div"); controls.className = "header-controls";
            const language = document.createElement("select"); language.className = "language-switcher"; language.setAttribute("aria-label", "Language"); language.title = "Language";
            [["tr", "TR"], ["en", "EN"], ["ar", "AR"]].forEach(([value, label]) => { const option = document.createElement("option"); option.value = value; option.textContent = label; language.appendChild(option); });
            language.addEventListener("change", () => window.pmSetLanguage(language.value));
            const account = document.createElement("div"); account.className = "account-menu";
            const favoritesHref = location.pathname.includes("/pages/") ? "favorites.html" : "pages/favorites.html";
            const alertsHref = location.pathname.includes("/pages/") ? "alerts.html" : "pages/alerts.html";
            account.innerHTML = '<button class="account-toggle" type="button" aria-label="Account menu" title="Account menu" aria-haspopup="true" aria-expanded="false"><svg viewBox="0 0 24 24" width="23" height="23" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="8" r="4"></circle><path d="M4.5 21c.7-4.2 3.2-6.3 7.5-6.3s6.8 2.1 7.5 6.3"></path></svg></button><div class="account-panel" hidden><p class="account-user-label" data-account-user hidden></p><button type="button" data-auth-action="login"><span data-pm-key="Sign in"></span><small data-auth-status="login"></small></button><button type="button" data-auth-action="register"><span data-pm-key="Register"></span><small data-auth-status="register"></small></button><a href="' + favoritesHref + '"><span data-pm-key="Favorites"></span></a><a href="' + alertsHref + '"><span data-pm-key="Price alerts"></span></a><button type="button" data-auth-action="logout" hidden><span data-pm-key="Log out"></span></button></div>';
            controls.append(language, account); navbar.appendChild(controls);
            const toggle = account.querySelector(".account-toggle"), panel = account.querySelector(".account-panel");
            const close = () => { panel.hidden = true; toggle.setAttribute("aria-expanded", "false"); };
            toggle.addEventListener("click", () => { panel.hidden = !panel.hidden; toggle.setAttribute("aria-expanded", String(!panel.hidden)); if (!panel.hidden) panel.querySelector("a,button")?.focus(); });
            account.addEventListener("keydown", e => { if (e.key === "Escape" && !panel.hidden) { close(); toggle.focus(); } });
            document.addEventListener("pointerdown", e => { if (!account.contains(e.target)) close(); });
        }
        controls.querySelectorAll("[data-pm-key]").forEach(el => el.textContent = window.pmT(el.dataset.pmKey));
        controls.querySelectorAll("small[data-pm-key]").forEach(el => el.textContent = window.pmT(el.dataset.pmKey));
        const accountToggle = controls.querySelector(".account-toggle");
        if (accountToggle) {
            const accountLabel = window.pmT("Account menu");
            accountToggle.setAttribute("aria-label", accountLabel);
            accountToggle.title = accountLabel;
        }
    }
    document.addEventListener("DOMContentLoaded", () => { addControls(); translateDocument(); });
    document.addEventListener("pm:language-change", () => addControls());
})();
