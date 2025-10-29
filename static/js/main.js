document.addEventListener('DOMContentLoaded', function() {
    AOS.init({
        duration: 1000,
        once: true,
        offset: 100
    });

    gsap.registerPlugin(ScrollTrigger);

    const hamburger = document.getElementById('hamburger');
    const mobileMenu = document.getElementById('mobile-menu');
    const header = document.getElementById('header');
    const searchBtn = document.querySelector('.search-btn');
    const searchOverlay = document.getElementById('search-overlay');
    const searchClose = document.getElementById('search-close');
    const cartBtn = document.querySelector('.cart-btn');
    const cartSidebar = document.getElementById('cart-sidebar');
    const cartClose = document.getElementById('cart-close');

    hamburger?.addEventListener('click', () => {
        hamburger.classList.toggle('active');
        mobileMenu.classList.toggle('active');
        document.body.style.overflow = mobileMenu.classList.contains('active') ? 'hidden' : '';
    });

    searchBtn?.addEventListener('click', (e) => {
        e.preventDefault();
        searchOverlay.classList.add('active');
        document.body.style.overflow = 'hidden';
    });

    searchClose?.addEventListener('click', () => {
        searchOverlay.classList.remove('active');
        document.body.style.overflow = '';
    });

    cartBtn?.addEventListener('click', (e) => {
        e.preventDefault();
        cartSidebar.classList.add('active');
        loadCartSidebar();
    });

    cartClose?.addEventListener('click', () => {
        cartSidebar.classList.remove('active');
    });

    window.addEventListener('scroll', () => {
        if (window.scrollY > 100) {
            header.classList.add('scrolled');
        } else {
            header.classList.remove('scrolled');
        }
    });

    const parallaxSections = document.querySelectorAll('.hero-section');
    parallaxSections.forEach(section => {
        const image = section.querySelector('.hero-image');
        if (image) {
            gsap.to(image, {
                yPercent: 30,
                ease: 'none',
                scrollTrigger: {
                    trigger: section,
                    start: 'top top',
                    end: 'bottom top',
                    scrub: true
                }
            });
        }
    });

    const fadeElements = document.querySelectorAll('.fade-in');
    fadeElements.forEach(el => {
        gsap.from(el, {
            scrollTrigger: {
                trigger: el,
                start: 'top 80%',
                toggleActions: 'play none none reverse'
            },
            y: 50,
            opacity: 0,
            duration: 1
        });
    });

    loadCartCount();
    loadWishlistCount();

    const newsletterForm = document.getElementById('newsletter-form');
    newsletterForm?.addEventListener('submit', async (e) => {
        e.preventDefault();
        showNotification('Thank you for subscribing!');
        newsletterForm.reset();
    });
});

async function loadCartCount() {
    try {
        const response = await fetch('/api/cart');
        const data = await response.json();
        const count = data.items.reduce((sum, item) => sum + item.quantity, 0);
        document.getElementById('cart-count').textContent = count;
    } catch (error) {
        console.error('Error loading cart count:', error);
    }
}

async function loadWishlistCount() {
    try {
        const response = await fetch('/api/wishlist');
        const data = await response.json();
        document.getElementById('wishlist-count').textContent = data.items.length;
    } catch (error) {
        console.error('Error loading wishlist count:', error);
    }
}

async function loadCartSidebar() {
    try {
        const response = await fetch('/api/cart');
        const data = await response.json();
        const content = document.getElementById('cart-sidebar-content');
        
        if (data.items.length === 0) {
            content.innerHTML = '<p class="cart-empty">Your cart is empty</p>';
        } else {
            content.innerHTML = data.items.map(item => `
                <div class="cart-item">
                    <img src="${item.image}" alt="${item.name}">
                    <div class="cart-item-info">
                        <h4>${item.name}</h4>
                        <p>Size: ${item.size || 'N/A'}</p>
                        <p>₹${item.price} x ${item.quantity}</p>
                    </div>
                    <button onclick="removeFromCart(${item.id})" class="remove-btn"><i class="fas fa-times"></i></button>
                </div>
            `).join('');
        }
        
        document.getElementById('cart-sidebar-total').textContent = `₹${data.total.toFixed(2)}`;
    } catch (error) {
        console.error('Error loading cart sidebar:', error);
    }
}

async function addToCart(productId, size, color) {
    try {
        const response = await fetch('/api/cart/add', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({
                product_id: productId,
                size: size,
                color: color,
                quantity: 1
            })
        });
        
        if (response.ok) {
            showNotification('Added to cart!');
            loadCartCount();
            document.getElementById('cart-sidebar').classList.add('active');
            loadCartSidebar();
        }
    } catch (error) {
        console.error('Error adding to cart:', error);
        showNotification('Error adding to cart', 'error');
    }
}

async function removeFromCart(itemId) {
    try {
        const response = await fetch(`/api/cart/remove/${itemId}`, {
            method: 'DELETE'
        });
        
        if (response.ok) {
            loadCartCount();
            loadCartSidebar();
            showNotification('Removed from cart');
        }
    } catch (error) {
        console.error('Error removing from cart:', error);
    }
}

async function addToWishlist(productId) {
    try {
        const response = await fetch('/api/wishlist/add', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({
                product_id: productId
            })
        });
        
        if (response.ok) {
            showNotification('Added to wishlist!');
            loadWishlistCount();
        }
    } catch (error) {
        console.error('Error adding to wishlist:', error);
    }
}

function showNotification(message, type = 'success') {
    const notification = document.getElementById('notification');
    notification.textContent = message;
    notification.classList.add('show');
    
    setTimeout(() => {
        notification.classList.remove('show');
    }, 3000);
}

function filterProducts(gender) {
    const products = document.querySelectorAll('.product-card');
    products.forEach(product => {
        if (gender === 'all' || product.dataset.gender === gender) {
            product.style.display = 'block';
            gsap.from(product, {
                opacity: 0,
                y: 30,
                duration: 0.5,
                ease: 'power2.out'
            });
        } else {
            product.style.display = 'none';
        }
    });
}
