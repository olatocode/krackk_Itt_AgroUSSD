# AgroUSSD - Agricultural Trading System
# A USSD-like interface for connecting farmers and buyers

import json
import os
from abc import ABC, abstractmethod
from datetime import datetime

# =====================================
# 1. Models - Data Structure Classes
# =====================================

class User(ABC):
    """Abstract base class for all users"""
    def __init__(self, name, phone, location, pin):
        self.name = name
        self.phone = phone
        self.location = location
        self.pin = pin
        self.created_at = datetime.now().isoformat()

    @abstractmethod
    def role(self):
        pass

    def to_dict(self):
        """Convert user object to dictionary"""
        data = vars(self).copy()
        data["role"] = self.role()
        return data


class Farmer(User):
    """Farmer user class"""
    def __init__(self, name, phone, location, pin, farm_size, crops=None):
        super().__init__(name, phone, location, pin)
        self.farm_size = farm_size
        if crops is None:
            self.crops = []
        else:
            self.crops = [c.strip().title() for c in crops if c.strip()]
        
    def role(self):
        return "Farmer"


class Buyer(User):
    """Buyer user class"""
    def role(self):
        return "Buyer"


class Harvest:
    """Harvest record class"""
    def __init__(self, farmer_name, phone, location, crop, qty, price):
        self.farmer_name = farmer_name
        self.phone = phone
        self.location = location
        self.crop = crop.title()
        self.qty = qty
        self.price = price
        self.recorded_at = datetime.now().isoformat()

    def to_dict(self):
        return vars(self)


# =====================================
# 2. Services - Business Logic Layer
# =====================================

class DataService:
    """Handles all data operations"""
    
    def __init__(self):
        self.DATA_DIR = "data"
        os.makedirs(self.DATA_DIR, exist_ok=True)
        
        self.USERS_FILE = os.path.join(self.DATA_DIR, "users.json")
        self.HARVESTS_FILE = os.path.join(self.DATA_DIR, "harvests.json")
        self.PRICES_FILE = os.path.join(self.DATA_DIR, "market_prices.json")

    def save_json(self, filepath, data, overwrite=False):
        """Save data to JSON file"""
        try:
            if overwrite or not os.path.exists(filepath):
                with open(filepath, "w") as f:
                    json.dump([data] if not isinstance(data, list) else data, f, indent=2)
            else:
                existing_data = self.load_json(filepath)
                existing_data.append(data)
                with open(filepath, "w") as f:
                    json.dump(existing_data, f, indent=2)
            return True
        except Exception as e:
            print(f"Error saving data: {e}")
            return False

    def load_json(self, filepath):
        """Load data from JSON file"""
        try:
            if not os.path.exists(filepath):
                return []
            with open(filepath, "r") as f:
                return json.load(f)
        except Exception as e:
            print(f"Error loading data: {e}")
            return []

    def phone_exists(self, phone):
        """Check if phone number already exists"""
        users = self.load_json(self.USERS_FILE)
        return any(u["phone"] == phone for u in users)

    def register_user(self, user):
        """Register a new user"""
        if self.phone_exists(user.phone):
            return False, "Phone number already registered"
        
        success = self.save_json(self.USERS_FILE, user.to_dict())
        return success, "Registration successful" if success else "Registration failed"

    def login(self, phone, pin):
        """Authenticate user login"""
        users = self.load_json(self.USERS_FILE)
        for user in users:
            if user["phone"] == phone and user["pin"] == pin:
                # Ensure role is set for backward compatibility
                if "role" not in user:
                    user["role"] = "Farmer" if "farm_size" in user else "Buyer"
                return user
        return None

    def record_harvest(self, harvest):
        """Record a new harvest"""
        return self.save_json(self.HARVESTS_FILE, harvest.to_dict())

    def search_products(self, crop_name):
        """Search for products by crop name"""
        harvests = self.load_json(self.HARVESTS_FILE)
        results = [h for h in harvests if h["crop"].lower() == crop_name.lower()]
        return sorted(results, key=lambda x: x["price"])  # Sort by price

    def set_market_price(self, crop_name, price):
        """Set or update market price for a crop"""
        prices = self.load_json(self.PRICES_FILE)
        crop_name = crop_name.title()
        
        # Update existing price or add new one
        found = False
        for p in prices:
            if p["crop"].lower() == crop_name.lower():
                p["price"] = price
                p["updated_at"] = datetime.now().isoformat()
                found = True
                break
        
        if not found:
            prices.append({
                "crop": crop_name,
                "price": price,
                "updated_at": datetime.now().isoformat()
            })
        
        return self.save_json(self.PRICES_FILE, prices, overwrite=True)

    def check_market_price(self, crop_name):
        """Get current market price for a crop"""
        prices = self.load_json(self.PRICES_FILE)
        for p in prices:
            if p["crop"].lower() == crop_name.lower():
                return p["price"]
        return None

    def get_all_crops(self):
        """Get list of all available crops"""
        harvests = self.load_json(self.HARVESTS_FILE)
        prices = self.load_json(self.PRICES_FILE)
        
        crop_set = set()
        crop_set.update([h["crop"] for h in harvests])
        crop_set.update([p["crop"] for p in prices])
        
        return sorted(list(crop_set))


# =====================================
# 3. USSD Interface - User Interface Layer
# =====================================

class USSDInterface:
    """Handles user interaction through USSD-like menu system"""
    
    def __init__(self):
        self.data_service = DataService()

    def validate_phone(self, phone):
        """Validate phone number format"""
        return phone.isdigit() and len(phone) >= 10

    def validate_pin(self, pin):
        """Validate PIN format"""
        return pin.isdigit() and len(pin) >= 4

    def safe_input(self, prompt, input_type=str, validation_func=None):
        """Get input with validation"""
        while True:
            try:
                value = input(prompt)
                if input_type == int:
                    value = int(value)
                elif input_type == float:
                    value = float(value)
                
                if validation_func and not validation_func(value):
                    print("Invalid input. Please try again.")
                    continue
                
                return value
            except ValueError:
                print(f"Please enter a valid {input_type.__name__}.")
            except KeyboardInterrupt:
                print("\nOperation cancelled.")
                return None

    def display_header(self, title):
        """Display a formatted header"""
        print(f"\n{'='*50}")
        print(f"{title:^50}")
        print(f"{'='*50}")

    def main_menu(self):
        """Display main menu and handle navigation"""
        while True:
            self.display_header("AgroUSSD - Agricultural Trading Platform")
            print("1. Register New Account")
            print("2. Login to Existing Account")
            print("3. View Market Prices")
            print("#00. Exit System")
            print("-" * 50)

            choice = input("Select option: ").strip()
            
            if choice == "1":
                self.registration_menu()
            elif choice == "2":
                self.login_menu()
            elif choice == "3":
                self.view_market_prices()
            elif choice == "#00":
                print("\nThank you for using AgroUSSD!")
                print("Goodbye! 👋")
                break
            else:
                print("❌ Invalid option. Please try again.")

    def registration_menu(self):
        """Handle user registration"""
        self.display_header("User Registration")
        
        name = input("Enter your full name: ").strip()
        if not name:
            print("❌ Name cannot be empty.")
            return
        
        phone = self.safe_input("Enter phone number: ", validation_func=self.validate_phone)
        if phone is None:
            return
            
        if self.data_service.phone_exists(phone):
            print("❌ Phone number already registered. Please login instead.")
            return
        
        location = input("Enter your location: ").strip()
        if not location:
            print("❌ Location cannot be empty.")
            return
            
        pin = self.safe_input("Create a 4-digit PIN: ", validation_func=self.validate_pin)
        if pin is None:
            return

        print("\nSelect account type:")
        print("F - Farmer (Sell agricultural products)")
        print("B - Buyer (Purchase agricultural products)")
        
        role = input("Choose (F/B): ").strip().upper()
        
        if role == "F":
            farm_size = input("Enter farm size (e.g., 2 hectares): ").strip()
            crops_input = input("Enter crops you grow (comma-separated): ").strip()
            crops = [c.strip() for c in crops_input.split(",") if c.strip()]
            
            user = Farmer(name, phone, location, pin, farm_size, crops)
        elif role == "B":
            user = Buyer(name, phone, location, pin)
        else:
            print("❌ Invalid selection.")
            return

        success, message = self.data_service.register_user(user)
        if success:
            print(f"✅ {message}")
            print(f"Welcome {name}! You can now login with your phone number and PIN.")
        else:
            print(f"❌ {message}")

    def login_menu(self):
        """Handle user login"""
        self.display_header("User Login")
        
        phone = self.safe_input("Phone number: ", validation_func=self.validate_phone)
        if phone is None:
            return
            
        pin = input("PIN: ").strip()
        
        user = self.data_service.login(phone, pin)
        if user:
            print(f"✅ Welcome back, {user['name']}!")
            
            if user["role"] == "Farmer":
                self.farmer_menu(user)
            else:
                self.buyer_menu(user)
        else:
            print("❌ Invalid credentials. Please check your phone number and PIN.")

    def farmer_menu(self, user):
        """Farmer-specific menu"""
        while True:
            self.display_header(f"Farmer Dashboard - {user['name']}")
            print("1. Record New Harvest")
            print("2. View Market Prices")
            print("3. Update Market Price")
            print("4. View My Profile")
            print("0. Logout")
            print("-" * 50)

            choice = input("Select option: ").strip()
            
            if choice == "1":
                self.record_harvest_menu(user)
            elif choice == "2":
                self.view_market_prices()
            elif choice == "3":
                self.update_market_price_menu()
            elif choice == "4":
                self.view_profile(user)
            elif choice == "0":
                print("✅ Logged out successfully.")
                break
            else:
                print("❌ Invalid option.")

    def buyer_menu(self, user):
        """Buyer-specific menu"""
        while True:
            self.display_header(f"Buyer Dashboard - {user['name']}")
            print("1. Search Products")
            print("2. View Market Prices")
            print("3. View My Profile")
            print("0. Logout")
            print("-" * 50)

            choice = input("Select option: ").strip()
            
            if choice == "1":
                self.search_products_menu()
            elif choice == "2":
                self.view_market_prices()
            elif choice == "3":
                self.view_profile(user)
            elif choice == "0":
                print("✅ Logged out successfully.")
                break
            else:
                print("❌ Invalid option.")

    def record_harvest_menu(self, user):
        """Handle harvest recording"""
        self.display_header("Record New Harvest")
        
        crop = input("Crop name: ").strip()
        if not crop:
            print("❌ Crop name cannot be empty.")
            return
        
        qty = self.safe_input("Quantity (kg): ", int)
        if qty is None or qty <= 0:
            print("❌ Quantity must be a positive number.")
            return
            
        price = self.safe_input("Price per kg (₦): ", float)
        if price is None or price <= 0:
            print("❌ Price must be a positive number.")
            return

        harvest = Harvest(user["name"], user["phone"], user["location"], crop, qty, price)
        
        if self.data_service.record_harvest(harvest):
            print("✅ Harvest recorded successfully!")
            print(f"📋 {qty}kg of {crop} at ₦{price}/kg")
        else:
            print("❌ Failed to record harvest.")

    def search_products_menu(self):
        """Handle product search"""
        self.display_header("Search Products")
        
        # Show available crops
        crops = self.data_service.get_all_crops()
        if crops:
            print("Available crops:", ", ".join(crops))
        
        crop = input("\nEnter crop name to search: ").strip()
        if not crop:
            print("❌ Please enter a crop name.")
            return
        
        results = self.data_service.search_products(crop)
        
        if not results:
            print(f"❌ No {crop} found in the system.")
            return
        
        print(f"\n🌾 Found {len(results)} listing(s) for {crop}:")
        print("-" * 70)
        print(f"{'Farmer':<20} {'Phone':<15} {'Location':<15} {'Qty(kg)':<10} {'Price(₦/kg)'}")
        print("-" * 70)
        
        for item in results:
            print(f"{item['farmer_name']:<20} {item['phone']:<15} {item['location']:<15} "
                  f"{item['qty']:<10} {item['price']}")

    def view_market_prices(self):
        """Display current market prices"""
        self.display_header("Current Market Prices")
        
        prices = self.data_service.load_json(self.data_service.PRICES_FILE)
        
        if not prices:
            print("❌ No market prices available.")
            return
        
        print(f"{'Crop':<20} {'Price (₦/kg)':<15} {'Last Updated'}")
        print("-" * 50)
        
        for price in sorted(prices, key=lambda x: x['crop']):
            updated = price.get('updated_at', 'Unknown')
            if updated != 'Unknown':
                # Format datetime for display
                try:
                    dt = datetime.fromisoformat(updated)
                    updated = dt.strftime('%Y-%m-%d %H:%M')
                except:
                    pass
            
            print(f"{price['crop']:<20} ₦{price['price']:<14} {updated}")

    def update_market_price_menu(self):
        """Handle market price updates"""
        self.display_header("Update Market Price")
        
        crop = input("Enter crop name: ").strip()
        if not crop:
            print("❌ Crop name cannot be empty.")
            return
        
        price = self.safe_input(f"Enter new price for {crop} (₦/kg): ", float)
        if price is None or price <= 0:
            print("❌ Price must be a positive number.")
            return
        
        if self.data_service.set_market_price(crop, price):
            print(f"✅ Market price for {crop} updated to ₦{price}/kg")
        else:
            print("❌ Failed to update market price.")

    def view_profile(self, user):
        """Display user profile information"""
        self.display_header(f"Profile - {user['name']}")
        
        print(f"Name: {user['name']}")
        print(f"Phone: {user['phone']}")
        print(f"Location: {user['location']}")
        print(f"Role: {user['role']}")
        
        if user['role'] == 'Farmer':
            print(f"Farm Size: {user.get('farm_size', 'Not specified')}")
            crops = user.get('crops', [])
            if crops:
                print(f"Crops: {', '.join(crops)}")
            else:
                print("Crops: Not specified")


# =====================================
# 4. Application Entry Point
# =====================================

def main():
    # """Main application entry point"""
    # try:
    #     app = USSDInterface()
    #     app.main_menu()
    # except KeyboardInterrupt:
    #     print("\n\nSystem interrupted by user. Goodbye!")
    # except Exception as e:
    #     print(f"\nAn unexpected error occurred: {e}")
    #     print("Please restart the application.")

    
    """Main application entry point"""
    try:
        # Keep asking until correct USSD code is entered
        while True:
            ussd_code = input("Enter USSD code to start (e.g., *888#): ").strip()
            
            if ussd_code == "*888#":
                print("✅ USSD session started successfully!")
                break
            else:
                print("❌ Invalid USSD code. Please try again.\n")
        
        app = USSDInterface()
        app.main_menu()
        
    except KeyboardInterrupt:
        print("\n\nSystem interrupted by user. Goodbye!")
    except Exception as e:
        print(f"\nAn unexpected error occurred: {e}")
        print("Please restart the application.")



if __name__ == "__main__":
    main()
