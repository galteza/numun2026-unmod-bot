import discord
from discord.ext import commands
import traceback

from configs import GuildConfigs
cfg = GuildConfigs()

class CommitteeControlView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)
        self.committees = {
            "WHO": {"category": cfg.who_category_id, "role": cfg.who_delegate_id},
            "ECOSOC": {"category": cfg.ecosoc_category_id, "role": cfg.ecosoc_delegate_id},
            "UNSC": {"category": cfg.unsc_category_id, "role": cfg.unsc_delegate_id},
            "UNEP": {"category": cfg.unep_category_id, "role": cfg.unep_delegate_id},
            "UNHCR": {"category": cfg.unhcr_category_id, "role": cfg.unhcr_delegate_id},
        }

    async def toggle_lockdown(self, interaction: discord.Interaction, target: str, lock: bool):
        guild = interaction.guild
        targets = self.committees.keys() if target == "ALL" else [target]
        
        for comm in targets:
            cat_id = self.committees[comm]["category"]
            role_id = self.committees[comm]["role"]
            
            category = guild.get_channel(cat_id)
            delegate_role = guild.get_role(role_id)
            
            if category and delegate_role:
                # 1. LOCK THE MAIN CATEGORY (Text and General Voice limits)
                overwrite = category.overwrites_for(delegate_role)
                overwrite.send_messages = False if lock else None 
                overwrite.speak = False if lock else None 
                
                try:
                    await category.set_permissions(delegate_role, overwrite=overwrite, reason=f"Control Panel by {interaction.user.name}")
                except Exception as e:
                    print(f"Failed to update category {comm}: {e}")

                # 2. LOCK INDIVIDUAL VOICE BLOC CHANNELS (RECURSIVE)
                for channel in category.voice_channels:
                    # Target only dynamically generated Voice blocs for permission changes
                    if channel.name.startswith("🔊｜"):
                        for target_obj, ch_overwrite in channel.overwrites.items():
                            # If the overwrite belongs to a human user (a delegate in the bloc)
                            if isinstance(target_obj, discord.Member) and not target_obj.bot:
                                ch_overwrite.send_messages = False if lock else True
                                ch_overwrite.speak = False if lock else True # Mute their mic too!
                                try:
                                    await channel.set_permissions(target_obj, overwrite=ch_overwrite)
                                except discord.HTTPException:
                                    pass

                    # 3. FORCE DISCONNECT EVERYONE (The Hard Pause)
                    if lock:
                        for connected_member in channel.members:
                            try:
                                # Moving a member to None kicks them from the Voice Channel entirely
                                await connected_member.move_to(None)
                            except discord.HTTPException:
                                pass

        state_en = "🔒 Locked & Disconnected" if lock else "🔓 Unlocked"
        state_jp = "🔒 ロック・強制退出完了" if lock else "🔓 解除されました"
        target_name = "All Committees / 全委員会" if target == "ALL" else target
        
        await interaction.followup.send(f"✅ **{target_name}** | {state_en} / {state_jp}", ephemeral=True)

    # ==========================================
    # LOCK BUTTONS (Red)
    # ==========================================
    @discord.ui.button(label="🔒 WHO", style=discord.ButtonStyle.red, row=0, custom_id="lock_who")
    async def lock_who(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.defer(ephemeral=True)
        await self.toggle_lockdown(interaction, "WHO", lock=True)

    @discord.ui.button(label="🔒 ECOSOC", style=discord.ButtonStyle.red, row=0, custom_id="lock_ecosoc")
    async def lock_ecosoc(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.defer(ephemeral=True)
        await self.toggle_lockdown(interaction, "ECOSOC", lock=True)

    @discord.ui.button(label="🔒 UNSC", style=discord.ButtonStyle.red, row=0, custom_id="lock_unsc")
    async def lock_unsc(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.defer(ephemeral=True)
        await self.toggle_lockdown(interaction, "UNSC", lock=True)

    @discord.ui.button(label="🔒 UNEP", style=discord.ButtonStyle.red, row=0, custom_id="lock_unep")
    async def lock_unep(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.defer(ephemeral=True)
        await self.toggle_lockdown(interaction, "UNEP", lock=True)

    @discord.ui.button(label="🔒 UNHCR", style=discord.ButtonStyle.red, row=0, custom_id="lock_unhcr")
    async def lock_unhcr(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.defer(ephemeral=True)
        await self.toggle_lockdown(interaction, "UNHCR", lock=True)

    # ==========================================
    # UNLOCK BUTTONS (Green)
    # ==========================================
    @discord.ui.button(label="🔓 WHO", style=discord.ButtonStyle.green, row=1, custom_id="unlock_who")
    async def unlock_who(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.defer(ephemeral=True)
        await self.toggle_lockdown(interaction, "WHO", lock=False)

    @discord.ui.button(label="🔓 ECOSOC", style=discord.ButtonStyle.green, row=1, custom_id="unlock_ecosoc")
    async def unlock_ecosoc(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.defer(ephemeral=True)
        await self.toggle_lockdown(interaction, "ECOSOC", lock=False)

    @discord.ui.button(label="🔓 UNSC", style=discord.ButtonStyle.green, row=1, custom_id="unlock_unsc")
    async def unlock_unsc(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.defer(ephemeral=True)
        await self.toggle_lockdown(interaction, "UNSC", lock=False)

    @discord.ui.button(label="🔓 UNEP", style=discord.ButtonStyle.green, row=1, custom_id="unlock_unep")
    async def unlock_unep(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.defer(ephemeral=True)
        await self.toggle_lockdown(interaction, "UNEP", lock=False)

    @discord.ui.button(label="🔓 UNHCR", style=discord.ButtonStyle.green, row=1, custom_id="unlock_unhcr")
    async def unlock_unhcr(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.defer(ephemeral=True)
        await self.toggle_lockdown(interaction, "UNHCR", lock=False)

    # ==========================================
    # MASTER CONTROLS (Grey/Blurple)
    # ==========================================
    @discord.ui.button(label="🛑 Lock ALL / 全ロック", style=discord.ButtonStyle.grey, row=2, custom_id="lock_all")
    async def lock_all(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.defer(ephemeral=True)
        await self.toggle_lockdown(interaction, "ALL", lock=True)

    @discord.ui.button(label="🟢 Unlock ALL / 全解除", style=discord.ButtonStyle.blurple, row=2, custom_id="unlock_all")
    async def unlock_all(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.defer(ephemeral=True)
        await self.toggle_lockdown(interaction, "ALL", lock=False)


class AdminControlsCog(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.Cog.listener()
    async def on_ready(self):
        self.bot.add_view(CommitteeControlView())

    @commands.command(name="setup_controls")
    @commands.has_permissions(administrator=True)
    async def setup_controls(self, ctx):
        embed = discord.Embed(
            title="🎛️ Secretariat Control Panel / 議長団コントロールパネル",
            description=(
                "Use the buttons below to **Lock (🔒)** or **Unlock (🔓)** committee categories.\n\n"
                "**What this does:**\n"
                "Locking a committee restricts delegates from sending messages in the main channels, recursively mutes microphones in all active Voice Blocs, **and forcefully disconnects everyone from those voice channels**.\n\n"
                "---\n\n"
                "下のボタンを使用して、各委員会のカテゴリーを**ロック（🔒）**または**解除（🔓）**します。\n"
                "ロックすると、メインチャンネルでのメッセージ送信が制限され、結成済みVoice Bloc内のマイクも自動的にミュートされ、**接続中の全代表が強制的に退出（切断）されます**。"
            ),
            color=discord.Color.dark_theme()
        )
        await ctx.send(embed=embed, view=CommitteeControlView())
        await ctx.message.delete()

async def setup(bot):
    await bot.add_cog(AdminControlsCog(bot))