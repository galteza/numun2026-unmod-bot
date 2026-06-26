import discord
from discord.ext import commands
import traceback

# Import your configs
from configs import GuildConfigs
cfg = GuildConfigs()

class CommitteeControlView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

        # Map each committee to its specific Category ID and Delegate Role ID
        self.committees = {
            "WHO": {"category": cfg.who_category_id, "role": cfg.who_delegate_id},
            "ECOSOC": {"category": cfg.ecosoc_category_id, "role": cfg.ecosoc_delegate_id},
            "UNSC": {"category": cfg.unsc_category_id, "role": cfg.unsc_delegate_id},
            "UNEP": {"category": cfg.unep_category_id, "role": cfg.unep_delegate_id},
            "UNHCR": {"category": cfg.unhcr_category_id, "role": cfg.unhcr_delegate_id},
        }

    async def toggle_lockdown(self, interaction: discord.Interaction, target: str, lock: bool):
        """Core logic to lock or unlock a specific category for its delegates."""
        guild = interaction.guild
        targets = self.committees.keys() if target == "ALL" else [target]
        
        success_count = 0

        for comm in targets:
            cat_id = self.committees[comm]["category"]
            role_id = self.committees[comm]["role"]
            
            category = guild.get_channel(cat_id)
            delegate_role = guild.get_role(role_id)
            
            if category and delegate_role:
                # True lock = send_messages is False. Unlock = send_messages is None (default/sync) or True.
                # Setting it to False explicitly disables typing while letting them read history.
                overwrite = category.overwrites_for(delegate_role)
                overwrite.send_messages = False if lock else None 
                
                try:
                    await category.set_permissions(delegate_role, overwrite=overwrite, reason=f"Control Panel by {interaction.user.name}")
                    success_count += 1
                except Exception as e:
                    print(f"Failed to update {comm}: {e}")

        # Bilingual Status Updates
        state_en = "🔒 Locked" if lock else "🔓 Unlocked"
        state_jp = "🔒 ロックされました" if lock else "🔓 解除されました"
        target_name = "All Committees / 全委員会" if target == "ALL" else target
        
        await interaction.followup.send(f"✅ **{target_name}** | {state_en} / {state_jp}", ephemeral=True)

    # ==========================================
    # ROW 1: LOCK BUTTONS (Red)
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
    # ROW 2: UNLOCK BUTTONS (Green)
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
    # ROW 3: MASTER CONTROLS (Grey/Blurple)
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
        # Keeps the panel active after bot restarts
        self.bot.add_view(CommitteeControlView())
        print("🎛️ Secretariat Master Controls Loaded!")

    @commands.command(name="setup_controls")
    @commands.has_permissions(administrator=True)
    async def setup_controls(self, ctx):
        """Run this in your private #staff-hq channel to spawn the panel."""
        embed = discord.Embed(
            title="🎛️ Secretariat Control Panel / 議長団コントロールパネル",
            description=(
                "Use the buttons below to **Lock (🔒)** or **Unlock (🔓)** committee categories.\n\n"
                "**What this does:**\n"
                "Locking a committee modifies the category permissions so delegates can *read* chat history, but cannot *send* new messages. "
                "Perfect for Voting Bloc or end-of-day pauses.\n\n"
                "---\n\n"
                "下のボタンを使用して、各委員会のカテゴリーを**ロック（🔒）**または**解除（🔓）**します。\n"
                "ロックすると、代表は過去のメッセージを閲覧できますが、新規メッセージの送信ができなくなります。（Voting Bloc等に最適です）"
            ),
            color=discord.Color.dark_theme()
        )
        
        await ctx.send(embed=embed, view=CommitteeControlView())
        await ctx.message.delete()

async def setup(bot):
    await bot.add_cog(AdminControlsCog(bot))