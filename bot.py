import logging
import json
import os
import io
import random
import asyncio
from datetime import datetime, timedelta
from typing import Optional, Dict, List, Tuple
import aiohttp
import aiofiles

from telegram import (
    Update, InlineKeyboardButton, InlineKeyboardMarkup, 
    InputMediaPhoto, ReplyKeyboardMarkup, KeyboardButton
)
from telegram.ext import (
    Application, CommandHandler, CallbackQueryHandler, 
    MessageHandler, filters, ContextTypes, ConversationHandler
)

from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageEnhance
import matplotlib.pyplot as plt
import matplotlib.patches as patches
from matplotlib.patches import FancyBboxPatch
import numpy as np
from io import BytesIO
import requests

# Configure logging
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# Conversation states
WAITING_COIN, WAITING_ENTRY, WAITING_EXIT, WAITING_AMOUNT, WAITING_TYPE = range(5)
WAITING_BACKGROUND = 10
CARD_STYLE_SELECTION = 11

class PnLCardGenerator:
    def __init__(self):
        self.backgrounds_path = "backgrounds/"
        self.fonts_path = "fonts/"
        self.create_directories()
        self.download_assets()
        
    def create_directories(self):
        """Create necessary directories"""
        os.makedirs(self.backgrounds_path, exist_ok=True)
        os.makedirs(self.fonts_path, exist_ok=True)
        os.makedirs("user_backgrounds", exist_ok=True)
        
    def download_assets(self):
        """Download default backgrounds and fonts if they don't exist"""
        # Create default backgrounds if they don't exist
        self.create_default_backgrounds()
        
    def create_default_backgrounds(self):
        """Create beautiful default backgrounds"""
        backgrounds = {
            "gradient_purple.png": self.create_gradient_bg((800, 600), [(60, 20, 80), (120, 60, 160)]),
            "gradient_blue.png": self.create_gradient_bg((800, 600), [(20, 60, 120), (60, 120, 200)]),
            "gradient_green.png": self.create_gradient_bg((800, 600), [(20, 80, 60), (60, 160, 120)]),
            "gradient_sunset.png": self.create_gradient_bg((800, 600), [(255, 94, 77), (255, 154, 0)]),
            "gradient_ocean.png": self.create_gradient_bg((800, 600), [(34, 193, 195), (253, 187, 45)]),
            "gradient_dark.png": self.create_gradient_bg((800, 600), [(44, 62, 80), (76, 161, 175)]),
        }
        
        for filename, img in backgrounds.items():
            filepath = os.path.join(self.backgrounds_path, filename)
            if not os.path.exists(filepath):
                img.save(filepath)
                
    def create_gradient_bg(self, size: Tuple[int, int], colors: List[Tuple[int, int, int]]) -> Image.Image:
        """Create a gradient background"""
        width, height = size
        img = Image.new('RGB', (width, height))
        draw = ImageDraw.Draw(img)
        
        # Create gradient
        for y in range(height):
            ratio = y / height
            r = int(colors[0][0] + (colors[1][0] - colors[0][0]) * ratio)
            g = int(colors[0][1] + (colors[1][1] - colors[0][1]) * ratio)
            b = int(colors[0][2] + (colors[1][2] - colors[0][2]) * ratio)
            draw.line([(0, y), (width, y)], fill=(r, g, b))
            
        # Add some noise for texture
        for _ in range(1000):
            x = random.randint(0, width-1)
            y = random.randint(0, height-1)
            brightness = random.randint(-20, 20)
            pixel = img.getpixel((x, y))
            new_pixel = tuple(max(0, min(255, c + brightness)) for c in pixel)
            img.putpixel((x, y), new_pixel)
            
        return img
        
    def get_fonts(self):
        """Get available fonts"""
        try:
            # Try to use custom fonts
            title_font = ImageFont.truetype("arial.ttf", 42)
            header_font = ImageFont.truetype("arial.ttf", 28)
            text_font = ImageFont.truetype("arial.ttf", 20)
            small_font = ImageFont.truetype("arial.ttf", 16)
        except:
            try:
                # Fallback fonts
                title_font = ImageFont.load_default()
                header_font = ImageFont.load_default()
                text_font = ImageFont.load_default()
                small_font = ImageFont.load_default()
            except:
                title_font = header_font = text_font = small_font = None
                
        return title_font, header_font, text_font, small_font
        
    def add_shadow_text(self, draw, position, text, font, fill_color, shadow_color=(0, 0, 0, 100)):
        """Add text with shadow effect"""
        x, y = position
        # Draw shadow
        draw.text((x + 2, y + 2), text, font=font, fill=shadow_color)
        # Draw main text
        draw.text((x, y), text, font=font, fill=fill_color)
        
    def create_kawaii_elements(self, draw, width, height):
        """Add kawaii decorative elements"""
        # Cute stars
        star_positions = [
            (width - 100, 50), (width - 50, 100), (50, 50), 
            (100, height - 100), (width - 150, height - 80)
        ]
        
        for x, y in star_positions:
            # Draw star
            star_size = random.randint(15, 25)
            star_points = []
            for i in range(10):
                angle = i * 36
                if i % 2 == 0:
                    radius = star_size
                else:
                    radius = star_size // 2
                px = x + radius * np.cos(np.radians(angle))
                py = y + radius * np.sin(np.radians(angle))
                star_points.append((px, py))
            
            draw.polygon(star_points, fill=(255, 255, 255, 150))
            
        # Cute hearts
        heart_positions = [(width - 80, height - 50), (80, height - 50)]
        for x, y in heart_positions:
            # Simple heart shape
            draw.ellipse([x-10, y-8, x+2, y+4], fill=(255, 182, 193))
            draw.ellipse([x-2, y-8, x+10, y+4], fill=(255, 182, 193))
            draw.polygon([(x-10, y-2), (x+10, y-2), (x, y+8)], fill=(255, 182, 193))
            
    def create_pepe_placeholder(self, size=100):
        """Create a simple Pepe placeholder"""
        img = Image.new('RGBA', (size, size), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)
        
        # Simple frog-like shape
        # Head
        draw.ellipse([10, 20, size-10, size-20], fill=(90, 150, 90), outline=(60, 120, 60), width=3)
        
        # Eyes
        eye_size = size // 8
        draw.ellipse([size//3-eye_size, size//3-eye_size, size//3+eye_size, size//3+eye_size], 
                    fill='white', outline='black', width=2)
        draw.ellipse([2*size//3-eye_size, size//3-eye_size, 2*size//3+eye_size, size//3+eye_size], 
                    fill='white', outline='black', width=2)
        
        # Pupils
        pupil_size = eye_size // 2
        draw.ellipse([size//3-pupil_size//2, size//3-pupil_size//2, size//3+pupil_size//2, size//3+pupil_size//2], 
                    fill='black')
        draw.ellipse([2*size//3-pupil_size//2, size//3-pupil_size//2, 2*size//3+pupil_size//2, size//3+pupil_size//2], 
                    fill='black')
        
        # Mouth
        draw.arc([size//3, 2*size//3-10, 2*size//3, 2*size//3+10], 0, 180, fill='black', width=3)
        
        return img
        
    def generate_simple_card(self, user_data, background_path=None, calculation_type='PNL'):
        """Generate a simple style PnL card"""
        try:
            width, height = 800, 600
            
            # Load background
            if background_path and os.path.exists(background_path):
                bg_img = Image.open(background_path).resize((width, height))
            else:
                # Use random default background
                bg_files = [f for f in os.listdir(self.backgrounds_path) if f.endswith('.png')]
                if bg_files:
                    bg_path = os.path.join(self.backgrounds_path, random.choice(bg_files))
                    bg_img = Image.open(bg_path).resize((width, height))
                else:
                    bg_img = self.create_gradient_bg((width, height), [(30, 30, 50), (60, 60, 100)])
            
            # Create overlay for better text visibility
            overlay = Image.new('RGBA', (width, height), (0, 0, 0, 120))
            bg_img = Image.alpha_composite(bg_img.convert('RGBA'), overlay)
            
            draw = ImageDraw.Draw(bg_img)
            title_font, header_font, text_font, small_font = self.get_fonts()
            
            # Add Pepe
            pepe = self.create_pepe_placeholder(80)
            bg_img.paste(pepe, (width - 120, 20), pepe)
            
            # Title
            self.add_shadow_text(draw, (50, 30), "PnL REPORT", title_font, (255, 255, 255))
            
            # Main stats box
            box_x, box_y = 50, 100
            box_width, box_height = 500, 300
            
            # Create rounded rectangle background
            box_overlay = Image.new('RGBA', (width, height), (0, 0, 0, 0))
            box_draw = ImageDraw.Draw(box_overlay)
            box_draw.rounded_rectangle(
                [box_x, box_y, box_x + box_width, box_y + box_height],
                radius=20, fill=(255, 255, 255, 30), outline=(255, 255, 255, 100), width=2
            )
            bg_img = Image.alpha_composite(bg_img, box_overlay)
            
            # Stats content
            total_pnl = user_data.get('total_pnl', 0)
            total_trades = len(user_data.get('trades', []))
            win_rate = user_data.get('win_rate', 0)
            
            # Calculate ROE if requested
            if calculation_type == 'ROE' and total_trades > 0:
                # ROE calculation (simplified)
                total_investment = sum(trade.get('entry_price', 0) * trade.get('amount', 0) 
                                     for trade in user_data.get('trades', []))
                roe = (total_pnl / total_investment * 100) if total_investment > 0 else 0
                main_metric = f"ROE: {roe:.2f}%"
            else:
                main_metric = f"Total PnL: ${total_pnl:.2f}"
            
            # PnL color
            pnl_color = (0, 255, 136) if total_pnl >= 0 else (255, 68, 68)
            
            # Main PnL
            self.add_shadow_text(draw, (box_x + 30, box_y + 40), main_metric, header_font, pnl_color)
            
            # Additional stats
            stats_y = box_y + 100
            self.add_shadow_text(draw, (box_x + 30, stats_y), f"Total Trades: {total_trades}", text_font, (255, 255, 255))
            self.add_shadow_text(draw, (box_x + 30, stats_y + 40), f"Win Rate: {win_rate:.1f}%", text_font, (255, 255, 255))
            
            # Profit/Loss indicator
            indicator_color = (0, 255, 136) if total_pnl >= 0 else (255, 68, 68)
            indicator_text = "📈 PROFIT" if total_pnl >= 0 else "📉 LOSS"
            self.add_shadow_text(draw, (box_x + 30, stats_y + 80), indicator_text, text_font, indicator_color)
            
            # Recent trades section
            trades_y = box_y + box_height + 30
            self.add_shadow_text(draw, (50, trades_y), "RECENT TRADES", header_font, (255, 255, 255))
            
            # Recent trades list
            recent_trades = user_data.get('trades', [])[-3:]
            trade_y = trades_y + 50
            
            for i, trade in enumerate(recent_trades):
                trade_color = (0, 255, 136) if trade.get('profit', False) else (255, 68, 68)
                trade_text = f"{trade.get('coin', 'N/A')}: {trade.get('pnl_percentage', 0):.2f}%"
                self.add_shadow_text(draw, (70, trade_y + i * 30), trade_text, text_font, trade_color)
            
            # Timestamp
            timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            self.add_shadow_text(draw, (50, height - 40), f"Generated: {timestamp}", small_font, (200, 200, 200))
            
            return bg_img.convert('RGB')
            
        except Exception as e:
            logger.error(f"Error generating simple card: {e}")
            return None
            
    def generate_kawaii_card(self, user_data, background_path=None, calculation_type='PNL'):
        """Generate a kawaii style PnL card"""
        try:
            width, height = 800, 600
            
            # Load background with kawaii colors
            if background_path and os.path.exists(background_path):
                bg_img = Image.open(background_path).resize((width, height))
            else:
                # Kawaii pastel background
                bg_img = self.create_gradient_bg((width, height), [(255, 192, 203), (255, 218, 185)])
            
            # Add kawaii overlay
            overlay = Image.new('RGBA', (width, height), (255, 255, 255, 50))
            bg_img = Image.alpha_composite(bg_img.convert('RGBA'), overlay)
            
            draw = ImageDraw.Draw(bg_img)
            title_font, header_font, text_font, small_font = self.get_fonts()
            
            # Add kawaii decorations
            self.create_kawaii_elements(draw, width, height)
            
            # Extra large Pepe for kawaii style
            pepe = self.create_pepe_placeholder(120)
            bg_img.paste(pepe, (width - 160, 30), pepe)
            
            # Kawaii title with cute styling
            title_bg = Image.new('RGBA', (300, 60), (255, 255, 255, 180))
            title_draw = ImageDraw.Draw(title_bg)
            title_draw.rounded_rectangle([0, 0, 299, 59], radius=30, fill=(255, 182, 193, 200))
            bg_img.paste(title_bg, (50, 20), title_bg)
            
            self.add_shadow_text(draw, (80, 35), "✨ PnL KAWAII ✨", header_font, (255, 105, 180))
            
            # Cute stats container
            container_y = 120
            container_height = 350
            
            # Main container with rounded corners and cute colors
            container_bg = Image.new('RGBA', (width - 100, container_height), (0, 0, 0, 0))
            container_draw = ImageDraw.Draw(container_bg)
            container_draw.rounded_rectangle(
                [0, 0, width - 101, container_height - 1],
                radius=25, fill=(255, 255, 255, 220), outline=(255, 182, 193), width=3
            )
            bg_img.paste(container_bg, (50, container_y), container_bg)
            
            # Stats with kawaii emojis
            total_pnl = user_data.get('total_pnl', 0)
            total_trades = len(user_data.get('trades', []))
            win_rate = user_data.get('win_rate', 0)
            
            # Calculate ROI if requested
            if calculation_type == 'ROI' and total_trades > 0:
                total_investment = sum(trade.get('entry_price', 0) * trade.get('amount', 0) 
                                     for trade in user_data.get('trades', []))
                roi = (total_pnl / total_investment * 100) if total_investment > 0 else 0
                main_metric = f"💝 ROI: {roi:.2f}%"
            else:
                main_metric = f"💰 Total PnL: ${total_pnl:.2f}"
            
            # Kawaii PnL colors
            pnl_color = (50, 205, 50) if total_pnl >= 0 else (255, 69, 0)
            
            # Main stats with cute positioning
            stats_x = 80
            stats_start_y = container_y + 40
            
            self.add_shadow_text(draw, (stats_x, stats_start_y), main_metric, header_font, pnl_color)
            
            # Cute stats with emojis
            cute_stats = [
                f"🎯 Total Trades: {total_trades}",
                f"🌟 Win Rate: {win_rate:.1f}%",
                f"{'🎉 SUGOI!' if total_pnl >= 0 else '💪 GANBATTE!'}"
            ]
            
            for i, stat in enumerate(cute_stats):
                color = (255, 105, 180) if i == 2 else (100, 100, 100)
                self.add_shadow_text(draw, (stats_x, stats_start_y + 60 + i * 40), stat, text_font, color)
            
            # Recent trades with kawaii styling
            trades_section_y = stats_start_y + 180
            self.add_shadow_text(draw, (stats_x, trades_section_y), "🌸 Recent Trades 🌸", header_font, (255, 105, 180))
            
            recent_trades = user_data.get('trades', [])[-3:]
            
            for i, trade in enumerate(recent_trades):
                trade_color = (50, 205, 50) if trade.get('profit', False) else (255, 69, 0)
                emoji = "✨" if trade.get('profit', False) else "💫"
                trade_text = f"{emoji} {trade.get('coin', 'N/A')}: {trade.get('pnl_percentage', 0):.2f}%"
                self.add_shadow_text(draw, (stats_x + 20, trades_section_y + 50 + i * 35), trade_text, text_font, trade_color)
            
            # Kawaii timestamp
            timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            self.add_shadow_text(draw, (50, height - 40), f"🕒 {timestamp}", small_font, (150, 150, 150))
            
            return bg_img.convert('RGB')
            
        except Exception as e:
            logger.error(f"Error generating kawaii card: {e}")
            return None

class PnLTracker:
    def __init__(self):
        self.data_file = 'pnl_data.json'
        self.user_data = {}
        self.group_data = {}
        self.user_preferences = {}
        self.card_generator = PnLCardGenerator()
        self.load_data()

    def load_data(self):
        """Load existing data from file"""
        try:
            if os.path.exists(self.data_file):
                with open(self.data_file, 'r') as f:
                    data = json.load(f)
                    self.user_data = data.get('users', {})
                    self.group_data = data.get('groups', {})
                    self.user_preferences = data.get('preferences', {})
        except Exception as e:
            logger.error(f"Error loading data: {e}")

    def save_data(self):
        """Save data to file"""
        try:
            data = {
                'users': self.user_data, 
                'groups': self.group_data,
                'preferences': self.user_preferences
            }
            with open(self.data_file, 'w') as f:
                json.dump(data, f, indent=2)
        except Exception as e:
            logger.error(f"Error saving data: {e}")

    def add_trade(self, user_id, group_id, coin, entry_price, exit_price, amount, trade_type):
        """Add a trade for a user"""
        user_key = str(user_id)
        group_key = str(group_id) if group_id else None
        
        # Initialize user data if not exists
        if user_key not in self.user_data:
            self.user_data[user_key] = {
                'trades': [],
                'total_pnl': 0,
                'win_rate': 0,
                'username': ''
            }
        
        # Initialize group data if not exists
        if group_key and group_key not in self.group_data:
            self.group_data[group_key] = {
                'total_pnl': 0,
                'members': {},
                'group_name': ''
            }

        # Calculate PnL
        if trade_type.lower() == 'long':
            pnl = (exit_price - entry_price) * amount
        else:  # short
            pnl = (entry_price - exit_price) * amount
        
        pnl_percentage = ((exit_price - entry_price) / entry_price) * 100
        if trade_type.lower() == 'short':
            pnl_percentage = -pnl_percentage

        trade = {
            'coin': coin.upper(),
            'entry_price': entry_price,
            'exit_price': exit_price,
            'amount': amount,
            'type': trade_type.lower(),
            'pnl': pnl,
            'pnl_percentage': pnl_percentage,
            'timestamp': datetime.now().isoformat(),
            'profit': pnl > 0
        }

        # Add trade to user
        self.user_data[user_key]['trades'].append(trade)
        self.user_data[user_key]['total_pnl'] += pnl
        
        # Calculate win rate
        profitable_trades = sum(1 for t in self.user_data[user_key]['trades'] if t['profit'])
        self.user_data[user_key]['win_rate'] = (profitable_trades / len(self.user_data[user_key]['trades'])) * 100

        # Add to group data if applicable
        if group_key:
            if user_key not in self.group_data[group_key]['members']:
                self.group_data[group_key]['members'][user_key] = {'pnl': 0, 'trades': 0}
            
            self.group_data[group_key]['members'][user_key]['pnl'] += pnl
            self.group_data[group_key]['members'][user_key]['trades'] += 1
            self.group_data[group_key]['total_pnl'] += pnl

        self.save_data()
        return trade

    def generate_pnl_card(self, user_id, style='simple', background_path=None, calculation_type='PNL'):
        """Generate a PnL card with specified style"""
        user_key = str(user_id)
        
        if user_key not in self.user_data:
            # Create empty user data for new users
            self.user_data[user_key] = {
                'trades': [],
                'total_pnl': 0,
                'win_rate': 0,
                'username': ''
            }
        
        user_data = self.user_data[user_key]
        
        if style.lower() == 'kawaii':
            return self.card_generator.generate_kawaii_card(user_data, background_path, calculation_type)
        else:
            return self.card_generator.generate_simple_card(user_data, background_path, calculation_type)

    def set_user_preference(self, user_id, key, value):
        """Set user preference"""
        user_key = str(user_id)
        if user_key not in self.user_preferences:
            self.user_preferences[user_key] = {}
        self.user_preferences[user_key][key] = value
        self.save_data()

    def get_user_preference(self, user_id, key, default=None):
        """Get user preference"""
        user_key = str(user_id)
        return self.user_preferences.get(user_key, {}).get(key, default)

# Initialize tracker
pnl_tracker = PnLTracker()

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Start command handler"""
    keyboard = [
        [InlineKeyboardButton("📊 Generate PnL Card", callback_data='generate_card')],
        [InlineKeyboardButton("➕ Add Trade", callback_data='add_trade_start')],
        [InlineKeyboardButton("⚙️ Settings", callback_data='settings')],
        [InlineKeyboardButton("📈 Statistics", callback_data='stats')],
        [InlineKeyboardButton("❓ Help", callback_data='help')]
    ]
    
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    welcome_text = """
🚀 **Welcome to Advanced PnL Tracker Bot!**

✨ **Features:**
• Beautiful customizable PnL cards
• Simple & Kawaii card styles  
• Custom backgrounds support
• ROE & ROI calculations
• Individual & group tracking

🎨 **Card Styles:**
• **Simple**: Clean, professional design
• **Kawaii**: Cute, colorful with decorations

📸 **Backgrounds:**
• Random curated backgrounds
• Upload your own images/GIFs

Click the buttons below to get started!
    """
    
    await update.message.reply_text(welcome_text, reply_markup=reply_markup, parse_mode='Markdown')

async def generate_card_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Show card generation menu"""
    query = update.callback_query
    await query.answer()
    
    keyboard = [
        [InlineKeyboardButton("🎨 Simple Style", callback_data='card_simple')],
        [InlineKeyboardButton("🌸 Kawaii Style", callback_data='card_kawaii')],
        [InlineKeyboardButton("🔙 Back", callback_data='back_main')]
    ]
    
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    text = """
🎨 **Choose Your Card Style:**

**🎨 Simple Style:**
• Clean and minimalistic design
• Professional appearance
• Perfect for serious traders

**🌸 Kawaii Style:**
• Playful and colorful design
• Cute decorative elements
• Fun and engaging look

Which style would you like?
    """
    
    await query.edit_message_text(text, reply_markup=reply_markup, parse_mode='Markdown')

async def card_style_selected(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle card style selection"""
    query = update.callback_query
    await query.answer()
    
    style = query.data.replace('card_', '')
    context.user_data['selected_style'] = style
    
    keyboard = [
        [InlineKeyboardButton("🎲 Random Background", callback_data='bg_random')],
        [InlineKeyboardButton("📁 Upload Custom", callback_data='bg_custom')],
        [InlineKeyboardButton("🔙 Back", callback_data='generate_card')]
    ]
    
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    style_name = "Simple" if style == 'simple' else "Kawaii"
    
    text = f"""
📸 **Background Options for {style_name} Style:**

**🎲 Random Background:**
• Choose from curated backgrounds
• Instantly generate your card

**📁 Upload Custom:**
• Use your own image/GIF
• Supports PNG and GIF formats
• Full personalization

**Calculation Options:**
• PNL: Total profit/loss
• ROE: Return on Equity %
• ROI: Return on Investment %

Choose your background option:
    """
    
    await query.edit_message_text(text, reply_markup=reply_markup, parse_mode='Markdown')

async def background_selected(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle background selection"""
    query = update.callback_query
    await query.answer()
    
    bg_type = query.data.replace('bg_', '')
    context.user_data['bg_type'] = bg_type
    
    if bg_type == 'random':
        # Show calculation type selection
        keyboard = [
            [InlineKeyboardButton("💰 PNL", callback_data='calc_PNL')],
            [InlineKeyboardButton("📈 ROE", callback_data='calc_ROE')],
            [InlineKeyboardButton("📊 ROI", callback_data='calc_ROI')],
            [InlineKeyboardButton("🔙 Back", callback_data=f"card_{context.user_data['selected_style']}")]
        ]
        
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        text = """
📊 **Choose Calculation Type:**

**💰 PNL (Profit & Loss):**
• Shows total profit/loss in dollars
• Most common trading metric

**📈 ROE (Return on Equity):**
• Percentage return on your equity
• Shows efficiency of capital use

**📊 ROI (Return on Investment):**
• Percentage return on investment
• Classic investment metric

Which calculation would you like to display?
        """
        
        await query.edit_message_text(text, reply_markup=reply_markup, parse_mode='Markdown')
        
    else:  # custom background
        text = """
📁 **Upload Custom Background**

Please send me your custom background image:

**Supported formats:** PNG, GIF
**Recommended size:** 800x600 pixels
**File size:** Max 20MB

Send your image now, or use /cancel to go back.
        """
        
        await query.edit_message_text(text, parse_mode='Markdown')
        context.user_data['waiting_for_background'] = True

async def calculation_selected(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle calculation type selection and generate card"""
    query = update.callback_query
    await query.answer()
    
    calc_type = query.data.replace('calc_', '')
    style = context.user_data.get('selected_style', 'simple')
    bg_type = context.user_data.get('bg_type', 'random')
    
    await query.edit_message_text("🎨 Generating your PnL card... Please wait!", parse_mode='Markdown')
    
    try:
        # Generate the card
        background_path = None
        if bg_type == 'custom' and 'custom_bg_path' in context.user_data:
            background_path = context.user_data['custom_bg_path']
        
        card_image = pnl_tracker.generate_pnl_card(
            user_id=query.from_user.id,
            style=style,
            background_path=background_path,
            calculation_type=calc_type
        )
        
        if card_image:
            # Convert PIL image to bytes
            img_bytes = io.BytesIO()
            card_image.save(img_bytes, format='PNG', quality=95)
            img_bytes.seek(0)
            
            style_emoji = "🎨" if style == 'simple' else "🌸"
            calc_emoji = {"PNL": "💰", "ROE": "📈", "ROI": "📊"}.get(calc_type, "📊")
            
            caption = f"{style_emoji} **{style.title()} Style PnL Card**\n{calc_emoji} **{calc_type} Calculation**"
            
            # Send the card
            await context.bot.send_photo(
                chat_id=query.message.chat_id,
                photo=img_bytes,
                caption=caption,
                parse_mode='Markdown'
            )
            
            # Show main menu again
            keyboard = [
                [InlineKeyboardButton("🎨 Generate Another Card", callback_data='generate_card')],
                [InlineKeyboardButton("➕ Add Trade", callback_data='add_trade_start')],
                [InlineKeyboardButton("📈 Statistics", callback_data='stats')]
            ]
            
            reply_markup = InlineKeyboardMarkup(keyboard)
            
            await context.bot.send_message(
                chat_id=query.message.chat_id,
                text="✨ Your PnL card has been generated! What would you like to do next?",
                reply_markup=reply_markup
            )
            
        else:
            await context.bot.send_message(
                chat_id=query.message.chat_id,
                text="❌ Error generating card. Please try again later."
            )
    
    except Exception as e:
        logger.error(f"Error in calculation_selected: {e}")
        await context.bot.send_message(
            chat_id=query.message.chat_id,
            text="❌ An error occurred while generating your card. Please try again."
        )

async def handle_custom_background(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle custom background upload"""
    if not context.user_data.get('waiting_for_background'):
        return
    
    if update.message.photo:
        try:
            # Get the highest quality photo
            photo = update.message.photo[-1]
            file = await context.bot.get_file(photo.file_id)
            
            # Create user background directory
            user_bg_dir = f"user_backgrounds/{update.effective_user.id}"
            os.makedirs(user_bg_dir, exist_ok=True)
            
            # Save the file
            file_path = f"{user_bg_dir}/custom_bg_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png"
            await file.download_to_drive(file_path)
            
            context.user_data['custom_bg_path'] = file_path
            context.user_data['waiting_for_background'] = False
            
            # Now show calculation type selection
            keyboard = [
                [InlineKeyboardButton("💰 PNL", callback_data='calc_PNL')],
                [InlineKeyboardButton("📈 ROE", callback_data='calc_ROE')],
                [InlineKeyboardButton("📊 ROI", callback_data='calc_ROI')]
            ]
            
            reply_markup = InlineKeyboardMarkup(keyboard)
            
            await update.message.reply_text(
                "✅ **Custom background uploaded successfully!**\n\n📊 **Choose calculation type:**",
                reply_markup=reply_markup,
                parse_mode='Markdown'
            )
            
        except Exception as e:
            logger.error(f"Error handling custom background: {e}")
            await update.message.reply_text("❌ Error uploading background. Please try again.")
    
    elif update.message.document:
        # Handle GIF files
        if update.message.document.mime_type in ['image/gif', 'image/png']:
            try:
                file = await context.bot.get_file(update.message.document.file_id)
                
                user_bg_dir = f"user_backgrounds/{update.effective_user.id}"
                os.makedirs(user_bg_dir, exist_ok=True)
                
                extension = 'gif' if update.message.document.mime_type == 'image/gif' else 'png'
                file_path = f"{user_bg_dir}/custom_bg_{datetime.now().strftime('%Y%m%d_%H%M%S')}.{extension}"
                await file.download_to_drive(file_path)
                
                context.user_data['custom_bg_path'] = file_path
                context.user_data['waiting_for_background'] = False
                
                keyboard = [
                    [InlineKeyboardButton("💰 PNL", callback_data='calc_PNL')],
                    [InlineKeyboardButton("📈 ROE", callback_data='calc_ROE')],
                    [InlineKeyboardButton("📊 ROI", callback_data='calc_ROI')]
                ]
                
                reply_markup = InlineKeyboardMarkup(keyboard)
                
                await update.message.reply_text(
                    "✅ **Custom background uploaded successfully!**\n\n📊 **Choose calculation type:**",
                    reply_markup=reply_markup,
                    parse_mode='Markdown'
                )
                
            except Exception as e:
                logger.error(f"Error handling custom background document: {e}")
                await update.message.reply_text("❌ Error uploading background. Please try again.")
        else:
            await update.message.reply_text("❌ Please upload a PNG or GIF file.")
    else:
        await update.message.reply_text("❌ Please upload an image file (PNG or GIF).")

async def add_trade_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Start add trade conversation"""
    query = update.callback_query
    await query.answer()
    
    text = """
➕ **Add New Trade**

Let's add your trade step by step.

**Step 1:** Enter the coin/token symbol (e.g., BTC, ETH, DOGE)
    """
    
    await query.edit_message_text(text, parse_mode='Markdown')
    context.user_data['adding_trade'] = True
    context.user_data['trade_step'] = 'coin'

async def add_trade_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Quick add trade command"""
    try:
        if len(context.args) != 5:
            keyboard = [[InlineKeyboardButton("➕ Add Trade Step by Step", callback_data='add_trade_start')]]
            reply_markup = InlineKeyboardMarkup(keyboard)
            
            await update.message.reply_text(
                "❌ **Quick Trade Format:**\n"
                "`/addtrade COIN ENTRY_PRICE EXIT_PRICE AMOUNT TYPE`\n\n"
                "**Example:** `/addtrade BTC 45000 47000 0.1 long`\n\n"
                "Or use the button below for step-by-step:",
                reply_markup=reply_markup,
                parse_mode='Markdown'
            )
            return
        
        coin = context.args[0].upper()
        entry_price = float(context.args[1])
        exit_price = float(context.args[2])
        amount = float(context.args[3])
        trade_type = context.args[4].lower()
        
        if trade_type not in ['long', 'short']:
            await update.message.reply_text("❌ Trade type must be 'long' or 'short'")
            return
        
        user_id = update.effective_user.id
        group_id = update.effective_chat.id if update.effective_chat.type != 'private' else None
        
        trade = pnl_tracker.add_trade(user_id, group_id, coin, entry_price, exit_price, amount, trade_type)
        
        profit_emoji = "🟢" if trade['profit'] else "🔴"
        pnl_sign = "+" if trade['pnl'] >= 0 else ""
        
        keyboard = [
            [InlineKeyboardButton("🎨 Generate PnL Card", callback_data='generate_card')],
            [InlineKeyboardButton("➕ Add Another Trade", callback_data='add_trade_start')]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        response = f"""
{profit_emoji} **Trade Added Successfully!**

**📊 Trade Details:**
• **Coin:** {trade['coin']}
• **Type:** {trade['type'].title()} Position
• **Entry:** ${trade['entry_price']:,.2f}
• **Exit:** ${trade['exit_price']:,.2f}
• **Amount:** {trade['amount']}
• **PnL:** {pnl_sign}${trade['pnl']:,.2f} ({pnl_sign}{trade['pnl_percentage']:.2f}%)

What would you like to do next?
        """
        
        await update.message.reply_text(response, reply_markup=reply_markup, parse_mode='Markdown')
        
    except ValueError:
        await update.message.reply_text("❌ Invalid number format. Please check your input.")
    except Exception as e:
        logger.error(f"Error adding trade: {e}")
        await update.message.reply_text("❌ An error occurred while adding the trade.")

async def handle_trade_input(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle step-by-step trade input"""
    if not context.user_data.get('adding_trade'):
        return
    
    step = context.user_data.get('trade_step')
    text = update.message.text.strip()
    
    try:
        if step == 'coin':
            context.user_data['trade_coin'] = text.upper()
            context.user_data['trade_step'] = 'entry'
            await update.message.reply_text(
                f"**Step 2:** Enter entry price for {text.upper()}\n\n"
                "Example: 45000",
                parse_mode='Markdown'
            )
            
        elif step == 'entry':
            context.user_data['trade_entry'] = float(text)
            context.user_data['trade_step'] = 'exit'
            await update.message.reply_text(
                f"**Step 3:** Enter exit price for {context.user_data['trade_coin']}\n\n"
                "Example: 47000",
                parse_mode='Markdown'
            )
            
        elif step == 'exit':
            context.user_data['trade_exit'] = float(text)
            context.user_data['trade_step'] = 'amount'
            await update.message.reply_text(
                f"**Step 4:** Enter amount traded\n\n"
                "Example: 0.1",
                parse_mode='Markdown'
            )
            
        elif step == 'amount':
            context.user_data['trade_amount'] = float(text)
            context.user_data['trade_step'] = 'type'
            
            keyboard = [
                [InlineKeyboardButton("📈 Long", callback_data='trade_type_long')],
                [InlineKeyboardButton("📉 Short", callback_data='trade_type_short')]
            ]
            reply_markup = InlineKeyboardMarkup(keyboard)
            
            await update.message.reply_text(
                "**Step 5:** Select trade type:",
                reply_markup=reply_markup,
                parse_mode='Markdown'
            )
            
    except ValueError:
        await update.message.reply_text("❌ Please enter a valid number.")
    except Exception as e:
        logger.error(f"Error handling trade input: {e}")
        await update.message.reply_text("❌ An error occurred. Please try again.")

async def handle_trade_type(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle trade type selection"""
    query = update.callback_query
    await query.answer()
    
    if not context.user_data.get('adding_trade'):
        return
    
    trade_type = query.data.replace('trade_type_', '')
    
    try:
        # Collect all trade data
        user_id = query.from_user.id
        group_id = query.message.chat_id if query.message.chat.type != 'private' else None
        
        trade = pnl_tracker.add_trade(
            user_id=user_id,
            group_id=group_id,
            coin=context.user_data['trade_coin'],
            entry_price=context.user_data['trade_entry'],
            exit_price=context.user_data['trade_exit'],
            amount=context.user_data['trade_amount'],
            trade_type=trade_type
        )
        
        # Clear trade data
        context.user_data['adding_trade'] = False
        for key in ['trade_coin', 'trade_entry', 'trade_exit', 'trade_amount', 'trade_step']:
            context.user_data.pop(key, None)
        
        profit_emoji = "🟢" if trade['profit'] else "🔴"
        pnl_sign = "+" if trade['pnl'] >= 0 else ""
        
        keyboard = [
            [InlineKeyboardButton("🎨 Generate PnL Card", callback_data='generate_card')],
            [InlineKeyboardButton("➕ Add Another Trade", callback_data='add_trade_start')],
            [InlineKeyboardButton("🏠 Main Menu", callback_data='back_main')]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        response = f"""
{profit_emoji} **Trade Added Successfully!**

**📊 Trade Summary:**
• **Coin:** {trade['coin']}
• **Type:** {trade['type'].title()} Position
• **Entry:** ${trade['entry_price']:,.2f}
• **Exit:** ${trade['exit_price']:,.2f}
• **Amount:** {trade['amount']}
• **PnL:** {pnl_sign}${trade['pnl']:,.2f} ({pnl_sign}{trade['pnl_percentage']:.2f}%)

What would you like to do next?
        """
        
        await query.edit_message_text(response, reply_markup=reply_markup, parse_mode='Markdown')
        
    except Exception as e:
        logger.error(f"Error completing trade: {e}")
        await query.edit_message_text("❌ An error occurred while saving the trade.")

async def show_statistics(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Show detailed statistics"""
    query = update.callback_query
    await query.answer()
    
    user_id = query.from_user.id
    user_key = str(user_id)
    
    if user_key not in pnl_tracker.user_data or not pnl_tracker.user_data[user_key]['trades']:
        text = """
📈 **Statistics**

❌ No trades found. Add some trades first to see statistics!
        """
        
        keyboard = [[InlineKeyboardButton("➕ Add Trade", callback_data='add_trade_start')]]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await query.edit_message_text(text, reply_markup=reply_markup, parse_mode='Markdown')
        return
    
    user_data = pnl_tracker.user_data[user_key]
    trades = user_data['trades']
    
    # Calculate statistics
    total_trades = len(trades)
    profitable_trades = sum(1 for trade in trades if trade['profit'])
    loss_trades = total_trades - profitable_trades
    win_rate = (profitable_trades / total_trades) * 100 if total_trades > 0 else 0
    
    total_pnl = user_data['total_pnl']
    avg_win = np.mean([trade['pnl'] for trade in trades if trade['profit']]) if profitable_trades > 0 else 0
    avg_loss = np.mean([trade['pnl'] for trade in trades if not trade['profit']]) if loss_trades > 0 else 0
    
    # Best and worst trades
    best_trade = max(trades, key=lambda x: x['pnl']) if trades else None
    worst_trade = min(trades, key=lambda x: x['pnl']) if trades else None
    
    # Recent performance (last 10 trades)
    recent_trades = trades[-10:]
    recent_pnl = sum(trade['pnl'] for trade in recent_trades)
    
    text = f"""
📈 **Detailed Statistics**

**📊 Overall Performance:**
• Total PnL: ${total_pnl:,.2f}
• Total Trades: {total_trades}
• Win Rate: {win_rate:.1f}%
• Profitable Trades: {profitable_trades}
• Loss Trades: {loss_trades}

**💰 Trade Analysis:**
• Average Win: ${avg_win:,.2f}
• Average Loss: ${avg_loss:,.2f}
• Best Trade: ${best_trade['pnl']:,.2f} ({best_trade['coin']})
• Worst Trade: ${worst_trade['pnl']:,.2f} ({worst_trade['coin']})

**📊 Recent Performance (Last 10):**
• Recent PnL: ${recent_pnl:,.2f}
• Recent Win Rate: {sum(1 for t in recent_trades if t['profit'])/len(recent_trades)*100:.1f}%
    """
    
    keyboard = [
        [InlineKeyboardButton("🎨 Generate PnL Card", callback_data='generate_card')],
        [InlineKeyboardButton("🔙 Back", callback_data='back_main')]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await query.edit_message_text(text, reply_markup=reply_markup, parse_mode='Markdown')

async def show_help(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Show help information"""
    query = update.callback_query
    await query.answer()
    
    text = """
❓ **Help & Commands**

**🎨 PnL Card Generation:**
• Choose between Simple & Kawaii styles
• Use random or custom backgrounds
• Select PNL, ROE, or ROI calculations

**➕ Adding Trades:**
• Quick: `/addtrade BTC 45000 47000 0.1 long`
• Step-by-step: Use the Add Trade button

**📊 Calculations:**
• **PNL:** Total profit/loss in dollars
• **ROE:** Return on Equity percentage
• **ROI:** Return on Investment percentage

**🎨 Card Styles:**
• **Simple:** Clean, professional design
• **Kawaii:** Cute, colorful with decorations

**📸 Custom Backgrounds:**
• Supported: PNG, GIF files
• Max size: 20MB
• Recommended: 800x600 pixels

**📱 Commands:**
• `/start` - Main menu
• `/addtrade` - Quick trade entry
• `/pnl` - Generate simple PnL card
• `/help` - Show this help

**💡 Tips:**
• Add trades regularly for accurate tracking
• Use custom backgrounds for personalization
• Try both card styles to see which you prefer
    """
    
    keyboard = [[InlineKeyboardButton("🔙 Back to Main Menu", callback_data='back_main')]]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await query.edit_message_text(text, reply_markup=reply_markup, parse_mode='Markdown')

async def back_to_main(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Return to main menu"""
    query = update.callback_query
    await query.answer()
    
    # Clear any ongoing processes
    context.user_data.clear()
    
    keyboard = [
        [InlineKeyboardButton("📊 Generate PnL Card", callback_data='generate_card')],
        [InlineKeyboardButton("➕ Add Trade", callback_data='add_trade_start')],
        [InlineKeyboardButton("⚙️ Settings", callback_data='settings')],
        [InlineKeyboardButton("📈 Statistics", callback_data='stats')],
        [InlineKeyboardButton("❓ Help", callback_data='help')]
    ]
    
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    text = """
🚀 **Advanced PnL Tracker Bot**

✨ Generate beautiful, customizable PnL cards with multiple styles and backgrounds!

What would you like to do?
    """
    
    await query.edit_message_text(text, reply_markup=reply_markup, parse_mode='Markdown')

async def quick_pnl_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Quick PnL card generation command"""
    user_id = update.effective_user.id
    
    try:
        # Generate simple card with random background
        card_image = pnl_tracker.generate_pnl_card(
            user_id=user_id,
            style='simple',
            background_path=None,
            calculation_type='PNL'
        )
        
        if card_image:
            img_bytes = io.BytesIO()
            card_image.save(img_bytes, format='PNG', quality=95)
            img_bytes.seek(0)
            
            await update.message.reply_photo(
                photo=img_bytes,
                caption="🎨 **Quick PnL Card Generated!**\n\nUse /start for more customization options.",
                parse_mode='Markdown'
            )
        else:
            await update.message.reply_text("❌ Error generating PnL card. Use /start to try the full interface.")
            
    except Exception as e:
        logger.error(f"Error in quick PnL command: {e}")
        await update.message.reply_text("❌ An error occurred. Please try again.")

def main():
    """Main function to run the bot"""
    # Replace with your bot token from BotFather
    BOT_TOKEN = "8013655012:AAEx5iPNd6KPlsl-h8uG1XrBCm-551_cKWM"  # Replace with your actual token
    
    # Create application
    application = Application.builder().token(BOT_TOKEN).build()
    
    # Command handlers
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("addtrade", add_trade_command))
    application.add_handler(CommandHandler("pnl", quick_pnl_command))
    application.add_handler(CommandHandler("help", show_help))
    
    # Callback query handlers
    application.add_handler(CallbackQueryHandler(generate_card_menu, pattern="generate_card"))
    application.add_handler(CallbackQueryHandler(card_style_selected, pattern="^card_(simple|kawaii)$"))
    application.add_handler(CallbackQueryHandler(background_selected, pattern="^bg_(random|custom)$"))
    application.add_handler(CallbackQueryHandler(calculation_selected, pattern="^calc_(PNL|ROE|ROI)$"))
    application.add_handler(CallbackQueryHandler(add_trade_start, pattern="add_trade_start"))
    application.add_handler(CallbackQueryHandler(handle_trade_type, pattern="^trade_type_(long|short)$"))
    application.add_handler(CallbackQueryHandler(show_statistics, pattern="stats"))
    application.add_handler(CallbackQueryHandler(show_help, pattern="help"))
    application.add_handler(CallbackQueryHandler(back_to_main, pattern="back_main"))
    
    # Message handlers
    application.add_handler(MessageHandler(
        filters.TEXT & ~filters.COMMAND, 
        handle_trade_input
    ))
    application.add_handler(MessageHandler(
        (filters.PHOTO | filters.Document.IMAGE), 
        handle_custom_background
    ))
    
    # Error handler
    async def error_handler(update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
        logger.error(f"Exception while handling an update: {context.error}")
    
    application.add_error_handler(error_handler)
    
    # Run the bot
    print("🚀 Advanced PnL Tracker Bot is starting...")
    print("📊 Features: Custom cards, backgrounds, ROE/ROI calculations")
    print("🎨 Styles: Simple & Kawaii designs available")
    application.run_polling(drop_pending_updates=True)

if __name__ == '__main__':
    main()