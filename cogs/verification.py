import discord
from discord.ext import commands
import traceback

# Import your configs
from configs import GuildConfigs

cfg = GuildConfigs()

class DenialReasonModal(discord.ui.Modal, title="Reason for Denial / 却下の理由"):
    """Modal that pops up ONLY for the Secretariat when they click Deny."""

    reason = discord.ui.TextInput(
        label="Explanation for Applicant / 申請者への説明",
        style=discord.TextStyle.paragraph,
        placeholder="e.g., Please provide your full name instead of an alias. / 本名を入力してください。",
        required=True,
        max_length=500
    )

    def __init__(self, applicant: discord.Member, review_message: discord.Message):
        super().__init__()
        self.applicant = applicant
        self.review_message = review_message

    async def on_submit(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True)
        
        # 1. DM the applicant with the Secretariat's reason
        try:
            dm_embed = discord.Embed(
                title="MUN Application Update / 認証に関するお知らせ",
                description=(
                    f"Hello {self.applicant.mention},\n\n"
                    "Your application was not approved for the following reason:\n"
                    f"**{self.reason.value}**\n\n"
                    "Please re-apply in the verification channel once fixed!\n\n"
                    "---\n\n"
                    "あなたの申請は以下の理由により却下されました：\n"
                    f"**{self.reason.value}**\n\n"
                    "修正の上、認証チャンネルから再度申請を行ってください。"
                ),
                color=discord.Color.red()
            )
            await self.applicant.send(embed=dm_embed)
        except discord.Forbidden:
            pass  # User has DMs closed
            
        # 2. Clean up the review queue panel so other staff know it's handled
        updated_embed = self.review_message.embeds[0]
        updated_embed.color = discord.Color.red()
        updated_embed.title = f"❌ Denied by {interaction.user.display_name} / 却下済み"
        updated_embed.add_field(name="Reason Given / 却下理由", value=self.reason.value, inline=False)
        
        await self.review_message.edit(embed=updated_embed, view=None)
        await interaction.followup.send("✅ Application denied and user notified. / 申請を却下し、ユーザーに通知しました。", ephemeral=True)


class AdminReviewView(discord.ui.View):
    """The interactive buttons attached to the application log in the staff channel."""
    def __init__(self, applicant: discord.Member):
        super().__init__(timeout=None)
        self.applicant = applicant

    @discord.ui.button(label="Accept / 承認", style=discord.ButtonStyle.green, custom_id="verify_accept")
    async def accept_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.defer()
        
        guild = interaction.guild
        unverified_role = guild.get_role(cfg.unverified_id)
        
        # Shift roles on the target applicant
        if unverified_role in self.applicant.roles:
            await self.applicant.remove_roles(unverified_role)

        # Update the admin review panel layout to show it's completed
        embed = interaction.message.embeds[0]
        embed.color = discord.Color.green()
        embed.title = f"🟢 Approved by {interaction.user.display_name} / 承認済み"
        
        await interaction.message.edit(embed=embed, view=None)
        
        # Send a quick confirmation to the chat
        await interaction.followup.send(f"✅ Approved {self.applicant.mention}! Make sure you assigned their committee role. / 承認しました！委員会のロールが付与されているか確認してください。", ephemeral=True)

        try:
            dm_embed = discord.Embed(
                title="Welcome to the Conference! / ようこそ！",
                description=(
                    f"Hello {self.applicant.mention},\n\n"
                    "Your verification is complete! You now have access to your committee's channels. "
                    "Please head to the Lobbying hub to start networking with other delegates.\n\n"
                    "---\n\n"
                    "認証が完了し、各委員会のチャンネルが解放されました！\n"
                    "ロビーイング広場（Lobbying Hub）へ向かい、他の代表との交渉を開始してください！"
                ),
                color=discord.Color.green()
            )
            await self.applicant.send(embed=dm_embed)
        except discord.Forbidden:
            pass  # User has DMs closed

    @discord.ui.button(label="Deny / 却下", style=discord.ButtonStyle.red, custom_id="verify_deny")
    async def deny_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_modal(DenialReasonModal(self.applicant, interaction.message))


class MUNVerificationModal(discord.ui.Modal, title="Delegate Verification / 認証フォーム"):
    """The direct Python modal for MUN registration"""
    
    full_name = discord.ui.TextInput(
        label="Full Name / フルネーム",
        style=discord.TextStyle.short,
        placeholder="e.g., Taro Yamada / 山田 太郎",
        required=True,
        max_length=50
    )
    
    committee = discord.ui.TextInput(
        label="Committee / 参加委員会",
        style=discord.TextStyle.short,
        placeholder="e.g., DISEC, WHO, UNSC",
        required=True,
        max_length=50
    )
    
    country = discord.ui.TextInput(
        label="Country (or Chair) / 担当国 または 議長",
        style=discord.TextStyle.short,
        placeholder="e.g., Japan, USA, or Dais",
        required=True,
        max_length=50
    )

    def __init__(self, bot):
        super().__init__()
        self.bot = bot

    async def on_submit(self, interaction: discord.Interaction):
        # Bilingual success message upon submitting the form
        await interaction.response.send_message(
            "✅ Thank you! Your application has been submitted for review by the Secretariat.\n\n"
            "✅ ありがとうございます！申請は運営事務局に送信され、現在審査中です。", 
            ephemeral=True
        )
        
        # Placeholder fetch (replace with your actual staff channel ID via config later)
        staff_channel = discord.utils.get(interaction.guild.text_channels, id=cfg.authentication_id) or interaction.channel
        
        embed = discord.Embed(
            title="📥 New Verification Request / 新規認証リクエスト",
            description=(
                f"**Applicant / 申請者:** {interaction.user.mention} ({interaction.user.name})\n\n"
                "⚠️ **Staff Note / 運営への注意:**\n"
                "Please change their Server Profile nickname to `[Country] Name` and assign their committee role **before** clicking Accept!\n"
                "「承認（Accept）」を押す前に、ニックネームを `[担当国] 氏名` に変更し、委員会のロールを付与してください！"
            ),
            color=discord.Color.blue()
        )
        embed.set_thumbnail(url=interaction.user.display_avatar.url)
        embed.add_field(name="Full Name / フルネーム", value=self.full_name.value, inline=False)
        embed.add_field(name="Committee / 参加委員会", value=self.committee.value, inline=False)
        embed.add_field(name="Country / 担当国", value=self.country.value, inline=False)
            
        view = AdminReviewView(interaction.user)
        await staff_channel.send(embed=embed, view=view)


class SetupView(discord.ui.View):
    """The static persistent button sitting in the public gatekeeping channel."""
    def __init__(self, bot):
        super().__init__(timeout=None)
        self.bot = bot

    @discord.ui.button(label="👤 Verify Here / ここから認証", style=discord.ButtonStyle.blurple, custom_id="trigger_apply")
    async def apply_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_modal(MUNVerificationModal(self.bot))


class VerificationCog(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.Cog.listener()
    async def on_ready(self):
        self.bot.add_view(SetupView(self.bot))
        print("🏛️ MUN Verification Cog Loaded!")

    @commands.command(name="setup_verify")
    @commands.has_permissions(administrator=True)
    async def setup_verify(self, ctx):
        """Run this admin command once in #verify-here to spawn the entry button."""
        embed = discord.Embed(
            title="【 Registration & Verification / 登録・認証のお願い 】",
            description=(
                "Please click the button below to provide your Country, Committee, and Full Name, and wait for your verification to finish. Thank you!\n\n"
                "下のボタンをクリックし、国名、参加委員会、そしてフルネームをご記入の上、認証が完了するまでしばらくお待ちください。\n"
                "ご協力ありがとうございます！"
            ),
            color=discord.Color.blue()
        )
        await ctx.send(embed=embed, view=SetupView(self.bot))

    @commands.Cog.listener()
    async def on_member_join(self, member: discord.Member):
        """Triggers instantly the millisecond a user connects to the server."""
        guild = member.guild
        unverified_role = guild.get_role(cfg.unverified_id)
        
        if unverified_role:
            try:
                await member.add_roles(unverified_role)
            except discord.Forbidden:
                print("❌ PERMISSION ERROR: The bot cannot assign roles. Move the Bot's role higher in Server Settings!")
            except discord.HTTPException as e:
                print(f"🚨 Network/API failed during auto-role: {e}")

async def setup(bot):
    await bot.add_cog(VerificationCog(bot))